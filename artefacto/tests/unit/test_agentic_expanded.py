"""A-min-estado-esq (005, exploración tras la compuerta): generación con subesquema y estado; corrección con el esquema
completo, como la de A-min. A-min-estado no cambia."""

from __future__ import annotations

from dataclasses import replace

from fixtures.scripted import ScriptedClient
from schema_agent.agentic.corrector import CorrectionPrompt
from schema_agent.agentic.expanded import (
    AMPLIFIED_PARAMS_PATH,
    AMinStateAmplified,
    AMinStateEscalation,
    AMinStateFullCorrection,
)
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import catalogue
from schema_agent.configs.stateful import CMin
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams

from .test_agentic_config import BAD, GOOD, SCHEMA, TEMPLATE, a_min, a_min_state, executor, fenced, schema_of, ti


def esq(client: ScriptedClient) -> AMinStateFullCorrection:
    cfg = AMinStateFullCorrection(
        client,
        inner=CMin(client=client, params=StateParams.load(DEFAULT_PARAMS_PATH), schema_of=schema_of),
        executor=executor,
        corrector=CorrectionPrompt(TEMPLATE),
        extractor_for=lambda _db: SqlElementExtractor(SCHEMA),
    )
    cfg.start_dialogue("concert_toy")
    return cfg


def test_generation_is_a_min_estado() -> None:
    a = ScriptedClient(model="simulado", script=[fenced(GOOD)])
    b = ScriptedClient(model="simulado", script=[fenced(GOOD)])
    out_a, out_b = a_min_state(a).answer(ti()), esq(b).answer(ti())
    assert a.prompts == b.prompts  # mismo prompt de generación (subesquema y bloque de estado)
    assert out_b.details["state_block"] == out_a.details["state_block"]
    assert out_b.details["agentic"]["reason"] == "first_ok"


def test_correction_uses_full_schema_prompt() -> None:
    client = ScriptedClient(model="simulado", script=[fenced(BAD), fenced(GOOD)])
    out = esq(client).answer(ti())
    generation, correction = client.prompts
    full = ConfigA0(client).build_prompt(ti())
    assert correction.startswith(full)  # el prompt de A0 con el esquema completo del turno
    assert out.details["state_block"] not in correction
    assert generation != full
    assert BAD in correction and "no such column: nme" in correction
    assert out.sql == GOOD and out.details["agentic"]["reason"] == "corrected"


def test_correction_bound_and_fingerprint() -> None:
    client = ScriptedClient(model="simulado", script=[])
    cfg = esq(client)
    assert cfg.correction_prompt_bound(ti()).startswith(ConfigA0(client).build_prompt(ti()))
    assert cfg.prompt_sha256 != a_min_state(client).prompt_sha256


def test_registered_in_s4() -> None:
    entry = next(e for e in catalogue() if e.name == "A-min-estado-esq")
    assert entry.built and entry.sprint == "S4"


def test_amplified_changes_only_depth_and_candidates() -> None:
    base, amp = StateParams.load(DEFAULT_PARAMS_PATH), StateParams.load(AMPLIFIED_PARAMS_PATH)
    assert (amp.neighbour_depth, amp.candidates_k) == (2, 5)
    assert (
        replace(amp, neighbour_depth=base.neighbour_depth, candidates_k=base.candidates_k, sha256=base.sha256) == base
    )


def test_amplified_uses_its_own_params() -> None:
    client = ScriptedClient(model="simulado", script=[])
    cfg = AMinStateAmplified(client)
    assert cfg.params_sha256 == StateParams.load(AMPLIFIED_PARAMS_PATH).sha256
    assert cfg.params_sha256 != esq(client).params_sha256


class FixedSource:
    """Candidatas fijas en lugar de las léxicas (como si vinieran de embeddings)."""

    def __init__(self, tables: list[str]) -> None:
        self.tables = tables

    def candidates(self, question: str, schema: object, k: int) -> list[tuple[str, int]]:
        return [(t, k - i) for i, t in enumerate(self.tables[:k])]


def emb(client: ScriptedClient, tables: list[str] | None = None) -> AMinStateEscalation:
    cfg = AMinStateEscalation(
        client,
        source=FixedSource(tables or list(SCHEMA.tables)[-1:]),
        full=a_min(client),
        executor=executor,
        schema_of=schema_of,
    )
    cfg.start_dialogue("concert_toy")
    return cfg


def test_emb_first_ok_uses_subschema_and_one_call() -> None:
    client = ScriptedClient(model="simulado", script=[fenced(GOOD)])
    out = emb(client).answer(ti())
    assert out.sql == GOOD and len(out.llm_calls) == 1
    assert out.details["agentic"]["reason"] == "first_ok"
    assert "restricted" in out.details and "escalated" not in out.details["agentic"]


def test_emb_candidates_replace_lexical() -> None:
    client = ScriptedClient(model="simulado", script=[fenced(GOOD)])
    last = list(SCHEMA.tables)[-1]
    out = emb(client, [last]).answer(ti())
    assert out.details["restricted"]["tables"].get(last) in {"candidate", "state", "neighbour"}


def test_emb_error_escalates_to_full_schema_a_min() -> None:
    client = ScriptedClient(model="simulado", script=[fenced(BAD), fenced(GOOD)])
    out = emb(client).answer(ti())
    generation, escalation = client.prompts
    assert escalation == ConfigA0(client).build_prompt(ti())  # A-min desde cero, sin el intento fallido
    assert BAD not in escalation and generation != escalation
    assert out.sql == GOOD and len(out.llm_calls) == 2
    esc = out.details["agentic"]["escalated"]
    assert esc["trigger"] == "error" and esc["first"]["sql"] == BAD
    assert out.details["agentic"]["reason"] == "first_ok"  # motivo del A-min del escalado


def test_emb_registered_in_s4() -> None:
    entry = next(e for e in catalogue() if e.name == "A-min-estado-emb")
    assert entry.built and entry.sprint == "S4"


def test_col_changes_only_the_instruction() -> None:
    from schema_agent.agentic.expanded import AMinStateKeepColumns

    base = StateParams.load(DEFAULT_PARAMS_PATH)
    col = StateParams.load(AMinStateKeepColumns.params_path)
    assert "keep the columns you selected earlier" in col.instruction
    assert replace(col, instruction=base.instruction, sha256=base.sha256) == base


def test_col_instruction_reaches_the_prompt() -> None:
    from schema_agent.agentic.expanded import AMinStateKeepColumns

    client = ScriptedClient(model="simulado", script=[fenced(GOOD)])
    cfg = AMinStateKeepColumns(
        client, source=FixedSource(list(SCHEMA.tables)[-1:]), full=a_min(client), executor=executor, schema_of=schema_of
    )
    cfg.start_dialogue("concert_toy")
    cfg.answer(ti())
    assert "keep the columns you selected earlier" in client.prompts[0]
    assert cfg.params_sha256 != emb(client).params_sha256
