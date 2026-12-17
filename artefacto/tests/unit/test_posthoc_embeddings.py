"""Candidatas por embeddings (005, R15), con un proveedor simulado: orden, caché, historial y límite de gasto."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from schema_agent.llm.client import BudgetExceeded
from schema_agent.posthoc.embeddings import CachedEmbedder, EmbeddingCandidates, normalized, table_text

from .test_agentic_config import SCHEMA

PRICES = {"gemini-embedding-001": {"input_usd_per_mtok": 0.15, "output_usd_per_mtok": 0.0}}


class Words:
    """Vector = presencia de unas palabras fijas."""

    def __init__(self, words: Sequence[str]) -> None:
        self.words = words
        self.calls: list[tuple[list[str], str]] = []

    def __call__(self, texts: Sequence[str], task: str) -> list[list[float]]:
        self.calls.append((list(texts), task))
        return [[float(w in t.lower()) + 0.01 for w in self.words] for t in texts]


def embedder(tmp: Path, call: Words, budget: float = 1.0) -> CachedEmbedder:
    return CachedEmbedder(call, tmp / "cache.jsonl", budget, prices=PRICES, sleep=lambda _s: None)


def test_table_text_and_norm() -> None:
    assert table_text("farm__farm_competition", ["Host_city_ID"]) == "farm farm competition: Host city ID"
    assert normalized([3.0, 4.0]) == [0.6, 0.8]


def test_top_k_by_similarity_and_history(tmp_path: Path) -> None:
    tables = list(SCHEMA.tables)
    call = Words(tables)
    source = EmbeddingCandidates(embedder(tmp_path, call))
    assert source.candidates(f"list every {tables[-1]}", SCHEMA, 1) == [(tables[-1], 1)]
    source.context = [f"about {tables[0]}"]
    assert source.candidates("show their names", SCHEMA, 1)[0][0] == tables[0]
    assert {task for _texts, task in call.calls} == {"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"}


def test_cache_avoids_second_call(tmp_path: Path) -> None:
    call = Words(["a"])
    embedder(tmp_path, call).embed(["a", "a", "b"], "RETRIEVAL_QUERY")
    assert call.calls == [(["a", "b"], "RETRIEVAL_QUERY")]
    again = embedder(tmp_path, call)
    assert len(again.embed(["b", "a"], "RETRIEVAL_QUERY")) == 2
    assert len(call.calls) == 1 and again.spent_usd == 0.0


def test_budget_stops_before_calling(tmp_path: Path) -> None:
    call = Words(["a"])
    with pytest.raises(BudgetExceeded):
        embedder(tmp_path, call, budget=0.0).embed(["a"], "RETRIEVAL_QUERY")
    assert call.calls == []


def test_retries_transient_errors(tmp_path: Path) -> None:
    class Flaky(Words):
        def __call__(self, texts: Sequence[str], task: str) -> list[list[float]]:
            if not self.calls:
                self.calls.append(([], task))
                raise ConnectionError("red")
            return super().__call__(texts, task)

    e = embedder(tmp_path, Flaky(["a"]))
    assert len(e.embed(["a"], "RETRIEVAL_QUERY")) == 1 and e.texts_sent == 1


def test_prefetch_batches_queries(tmp_path: Path) -> None:
    call = Words(["a"])
    source = EmbeddingCandidates(embedder(tmp_path, call))
    source.prefetch([f"q{i}" for i in range(150)])
    assert [len(texts) for texts, _task in call.calls] == [100, 50]
    source.context = ["q1"]
    assert source.query_text("q2") == "q1 q2"
