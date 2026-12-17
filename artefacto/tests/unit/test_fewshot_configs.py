"""Registration, frozen fingerprints and cache-only runtime."""

import hashlib
from pathlib import Path

import pytest

from schema_agent.agentic.config import AMin, SqliteExecutor
from schema_agent.agentic.expanded import AMinStateKeepColumns, _CMinWith
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import catalogue, get_config
from schema_agent.data.schema import get_schema
from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.types import BankItem
from schema_agent.fewshot.wrapper import FewshotWrapper, module_hash
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput
from unit._embedders import FixedEmbedder
from unit._roots import make_root
from unit._schemas import make_schema
from unit.test_inherit_wrapper import Scripted


class FixedSource:
    def candidates(self, question: str, schema: object, k: int) -> list[tuple[str, int]]:
        return [("singer", k)]


@pytest.mark.parametrize("k", [1, 2, 3])
@pytest.mark.parametrize("suffix", ["", "v"])
def test_registered_pairs_and_hashes(k: int, suffix: str) -> None:
    client = FakeClient(model="simulado")
    bank = ExampleBank([BankItem(0, 1, "other", "example", "SELECT 1")])
    embedder = FixedEmbedder({"example": [1, 0]})
    full = get_config(
        f"A-min-ej{k}{suffix}", client=client, bank=bank, embedder=embedder, schema_of=lambda _: make_schema()
    )
    assert isinstance(full.inner, FewshotWrapper) and isinstance(full.inner.inner, ConfigA0)
    frozen_full = AMin(client)
    assert full.params_sha256 == frozen_full.params_sha256
    assert (
        full.prompt_sha256
        == hashlib.sha256((frozen_full.prompt_sha256 + module_hash(bank.sha256)).encode()).hexdigest()
    )
    state = get_config(
        f"A-min-estado-col-ej{k}{suffix}",
        client=client,
        bank=bank,
        embedder=embedder,
        source=FixedSource(),
        schema_of=lambda _: make_schema(),
    )
    assert isinstance(state, AMinStateKeepColumns)
    assert isinstance(state.inner, FewshotWrapper) and isinstance(state.inner.inner, _CMinWith)
    assert state.full.name == full.name
    assert state.inner.cache is state.full.inner.cache
    frozen_state = AMinStateKeepColumns(
        client, source=FixedSource(), full=frozen_full, schema_of=lambda _: make_schema()
    )
    assert state.params_sha256 == frozen_state.params_sha256
    assert (
        state.prompt_sha256
        == hashlib.sha256((frozen_state.prompt_sha256 + module_hash(bank.sha256)).encode()).hexdigest()
    )
    assert all(next(e for e in catalogue() if e.name == n).sprint == "S4c" for n in (full.name, state.name))
    assert len(full.prompt_sha256) == len(hashlib.sha256().hexdigest())


def test_runtime_cache_miss_requests_bank() -> None:
    client = FakeClient(model="simulado")
    cfg = get_config("A-min-ej1", client=client, bank=ExampleBank([BankItem(0, 1, "other", "example", "SELECT 1")]))
    with pytest.raises(RuntimeError, match="fewshot-bank"):
        cfg.build_prompt(TurnInput(1, [], [], "question", "DDL", "db"))
    assert client.calls == 0


@pytest.mark.parametrize("name", ["A-min-ej1v", "A-min-estado-col-ej1v"])
def test_corrected_sql_value_lookup_and_fallback(tmp_path: Path, name: str) -> None:
    root = make_root(tmp_path / "data")
    first = "SELECT bad FROM album WHERE title = 'dos'"
    correction = "SELECT title FROM album WHERE title = 'uno'"
    script = [first, correction] if "estado" not in name else [first, first, correction]
    client = Scripted(model="simulado", script=script)
    bank = ExampleBank([BankItem(1, 1, "other", "example", "SELECT 1")])
    embedder = FixedEmbedder({"example": [1, 0], "show": [1, 0]})
    kwargs = dict(client=client, root=root, bank=bank, embedder=embedder)
    if "estado" in name:
        kwargs.update(source=FixedSource(), executor=SqliteExecutor(root), schema_of=lambda db: get_schema(db, root))
    config = get_config(name, **kwargs)
    config.start_dialogue("toy_music")
    out = config.answer(TurnInput(1, [], [], "show", get_schema("toy_music", root).ddl, "toy_music"))
    assert "'Uno'" in out.sql
    fixes = out.details["fewshot"]["value_fixes"]
    assert any(f["stage"] == "generation" and f["status"] == "replaced" for f in fixes)
    assert any(f["stage"] == "correction" and f["status"] == "replaced" for f in fixes)
    assert len([text for task, text in embedder.requested if text == "show"]) == 1


def test_state_arm_keeps_frozen_candidate_source() -> None:
    """Reviewer fix (2026-12-09): without injection, the Ag+E2 arm keeps the frozen embedding source (SC-002)."""
    from schema_agent.paths import RUNS
    from schema_agent.posthoc.embeddings import CachedEmbedder

    client = FakeClient(model="simulado")
    bank = ExampleBank([BankItem(0, 1, "other", "example", "SELECT 1")])
    state = get_config(
        "A-min-estado-col-ej1", client=client, bank=bank, embedder=FixedEmbedder({}), schema_of=lambda _: make_schema()
    )
    frozen = AMinStateKeepColumns(client, schema_of=lambda _: make_schema())
    assert isinstance(state.embedder, CachedEmbedder) and isinstance(frozen.embedder, CachedEmbedder)
    assert state.embedder._path == frozen.embedder._path == RUNS / "embeddings.jsonl"
    assert state.embedder.budget_usd == frozen.embedder.budget_usd
    assert client.calls == 0
