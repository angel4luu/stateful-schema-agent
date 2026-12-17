"""Registro, huellas, reserva y respaldo de las seis configuraciones (006)."""

import hashlib
from pathlib import Path

import pytest

from schema_agent.agentic.config import AMin
from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS, SEPARATOR
from schema_agent.agentic.expanded import AMinStateKeepColumns, _CMinWith
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import catalogue, get_config
from schema_agent.inherit.wrapper import InheritWrapper
from schema_agent.llm.client import BudgetExceeded
from schema_agent.llm.fake import FakeClient
from schema_agent.models import Execution, TurnInput
from unit._schemas import make_schema


class FixedSource:
    def candidates(self, question: str, schema: object, k: int) -> list[tuple[str, int]]:
        return [("singer", k)]


def ti() -> TurnInput:
    return TurnInput(2, ["old"], ["SELECT name FROM singer"], "new", "DDL", "concert_toy")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize("k", (1, 2, 3))
def test_registration_wrapping_and_fingerprints(k: int) -> None:
    client = FakeClient(model="simulado")
    base = AMin(client)
    full = get_config(f"A-min-r{k}", client=client)
    assert isinstance(full.inner, InheritWrapper) and isinstance(full.inner.inner, ConfigA0)
    assert full.params_sha256 == base.params_sha256
    prompt_dir = Path(__file__).parents[2] / "src/schema_agent/inherit/prompts"
    parts = [prompt_dir / f"seccion_v{k}.txt"]
    if k != 2:
        parts.insert(0, prompt_dir / "decision.txt")
    expected = sha(base.prompt_sha256 + "".join(sha(p.read_text()) for p in parts))
    assert full.prompt_sha256 == expected
    state = get_config(f"A-min-estado-col-r{k}", client=client, source=FixedSource(), schema_of=lambda _: make_schema())
    assert isinstance(state, AMinStateKeepColumns)
    assert isinstance(state.inner, InheritWrapper) and isinstance(state.inner.inner, _CMinWith)
    assert state.full.name == f"A-min-r{k}"
    assert state.inner.cache is state.full.inner.cache
    frozen_state = AMinStateKeepColumns(client, source=FixedSource(), full=base, schema_of=lambda _: make_schema())
    assert state.params_sha256 == frozen_state.params_sha256
    assert state.prompt_sha256 == sha(frozen_state.prompt_sha256 + "".join(sha(p.read_text()) for p in parts))
    assert next(e for e in catalogue() if e.name == full.name).sprint == "S4b"
    assert next(e for e in catalogue() if e.name == state.name).sprint == "S4b"


def test_frozen_regression() -> None:
    client = FakeClient(model="simulado")
    before = AMin(client)
    before_state = AMinStateKeepColumns(client, source=FixedSource(), full=before, schema_of=lambda _: make_schema())
    old = (before.prompt_sha256, before.build_prompt(ti()), before_state.prompt_sha256, before_state.build_prompt(ti()))
    import schema_agent.inherit.configs  # noqa: F401

    after = AMin(client)
    after_state = AMinStateKeepColumns(client, source=FixedSource(), full=after, schema_of=lambda _: make_schema())
    assert old == (
        after.prompt_sha256,
        after.build_prompt(ti()),
        after_state.prompt_sha256,
        after_state.build_prompt(ti()),
    )


@pytest.mark.parametrize("name", ["A-min-r1", "A-min-estado-col-r1"])
def test_decision_reservation_at_boundary(name: str) -> None:
    client = FakeClient(model="simulado")
    kwargs = {"client": client, "schema_of": lambda _: make_schema()}
    if "estado" in name:
        kwargs["source"] = FixedSource()
    cfg = get_config(name, **kwargs)
    current = ti()
    generation = client.count_tokens(cfg.build_prompt(current))
    if "estado" in name:
        full = client.count_tokens(cfg.full.build_prompt(current))
        correction = client.count_tokens(cfg.full.correction_prompt_bound(current)) + CORRECTION_ALLOWANCE_TOKENS
        base_needed = sum(client.max_call_cost_usd(n) for n in (generation, full, correction))
    else:
        block = client.count_tokens(SEPARATOR + cfg.corrector.empty_block())
        correction = generation + block + CORRECTION_ALLOWANCE_TOKENS
        base_needed = client.max_call_cost_usd(generation) + client.max_call_cost_usd(correction)
    prompt = cfg.inner.decision_prompt_bound(current)
    assert prompt is not None
    decision_cost = client.max_call_cost_usd(client.count_tokens(prompt))
    client.budget_usd = base_needed
    with pytest.raises(BudgetExceeded) as error:
        cfg._reserve(current)
    assert error.value.upper == pytest.approx(base_needed + decision_cost)


def test_state_escalation_reuses_decision() -> None:
    from unit.test_inherit_wrapper import Scripted

    client = Scripted(
        model="simulado",
        script=[
            "C1: keep\nC2: keep",
            "```sql\nSELECT bad FROM singer\n```",
            "```sql\nSELECT name FROM singer\n```",
        ],
    )
    cfg = get_config(
        "A-min-estado-col-r1",
        client=client,
        source=FixedSource(),
        schema_of=lambda _: make_schema(),
        executor=lambda db_id, sql: Execution(
            ok="bad" not in sql, rows=[[1]] if "bad" not in sql else [], error="bad SQL" if "bad" in sql else None
        ),
    )
    cfg.start_dialogue("concert_toy")
    out = cfg.answer(ti())
    assert out.details["agentic"]["escalated"]["trigger"] == "error"
    assert out.details["inherit"]["reused"]
    assert sum("Previous questions:" in p and "Constraints:" in p for p in client.prompts) == 1
