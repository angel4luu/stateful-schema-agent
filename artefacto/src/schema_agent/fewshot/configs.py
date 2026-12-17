"""Registered Ag and Ag+E2 variants with examples and optional value lookup."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, cast

from schema_agent.agentic.config import AgenticConfig, SqliteExecutor
from schema_agent.agentic.expanded import AMinStateKeepColumns
from schema_agent.agentic.graph import Executor
from schema_agent.agentic.types import FinalReason
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import register
from schema_agent.context.candidates import CandidateSource
from schema_agent.data.schema import DbSchema, get_schema
from schema_agent.data.sparc import db_path
from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.cache import CacheOnlyEmbedder
from schema_agent.fewshot.retrieval import ExampleRetriever
from schema_agent.fewshot.types import FewshotVariant
from schema_agent.fewshot.values import ValueFixer
from schema_agent.fewshot.wrapper import FewshotWrapper, RetrievalCache, module_hash
from schema_agent.llm.client import LLMClient
from schema_agent.models import ConfigOutput, TurnInput
from schema_agent.paths import RUNS
from schema_agent.posthoc.embeddings import Embedder
from schema_agent.state.elements import SqlElementExtractor

_EMBEDDING_FINGERPRINT = "embeddings:gemini-embedding-001:768"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _retriever(bank: ExampleBank | None, embedder: Embedder | None, variant: FewshotVariant) -> ExampleRetriever:
    bank = bank if bank is not None else ExampleBank.default()
    embedder = embedder if embedder is not None else CacheOnlyEmbedder(RUNS / "cache" / "ejemplos.jsonl")
    return ExampleRetriever(bank, embedder, variant)


class _AMinEj(AgenticConfig):
    sprint = "S4c"
    version = "1"
    variant: FewshotVariant
    with_values = False

    def __init__(
        self,
        client: LLMClient,
        root: Path | str | None = None,
        *,
        bank: ExampleBank | None = None,
        embedder: Embedder | None = None,
        executor: Executor | None = None,
        schema_of: Callable[[str], DbSchema] | None = None,
        retriever: ExampleRetriever | None = None,
        cache: RetrievalCache | None = None,
    ) -> None:
        schema_of = schema_of or partial(get_schema, root=root)
        self.fixer_for: Callable[[str], ValueFixer] | None = (
            (lambda db_id: ValueFixer(db_path(db_id, root), schema_of(db_id))) if self.with_values else None
        )
        self.fewshot_inner = FewshotWrapper(
            ConfigA0(client), client, retriever or _retriever(bank, embedder, self.variant), self.fixer_for, cache
        )
        super().__init__(
            self.fewshot_inner,
            client,
            executor or SqliteExecutor(root),
            extractor_for=lambda db_id: SqlElementExtractor(schema_of(db_id)),
        )
        self.base_prompt_sha256 = _sha(self.fewshot_inner.inner.prompt_sha256 + self.corrector.sha256)
        self.prompt_sha256 = _sha(self.base_prompt_sha256 + module_hash(self.fewshot_inner.retriever.bank.sha256))
        self.last_fewshot: dict[str, Any] | None = None

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        out = super().answer(turn_input)
        if self.fixer_for is not None and out.details["agentic"]["reason"] == FinalReason.CORRECTED.value:
            start = time.monotonic()
            out.sql, fixes = self.fixer_for(turn_input.db_id).fix(out.sql)
            out.details["fewshot"]["value_fixes"].extend({**fix.to_dict(), "stage": "correction"} for fix in fixes)
            out.details["fewshot"]["latency_ms"] += (time.monotonic() - start) * 1000
            out.details["agentic"]["final_sql"] = out.sql
        self.last_fewshot = out.details.get("fewshot")
        return out


@register("A-min-ej1")
class AMinEj1(_AMinEj):
    name, label, description, variant = (
        "A-min-ej1",
        "A-min + ejemplos V1",
        "Tres ejemplos por pregunta",
        FewshotVariant.V1,
    )


@register("A-min-ej2")
class AMinEj2(_AMinEj):
    name, label, description, variant = (
        "A-min-ej2",
        "A-min + ejemplos V2",
        "Seis ejemplos por pregunta",
        FewshotVariant.V2,
    )


@register("A-min-ej3")
class AMinEj3(_AMinEj):
    name, label, description, variant = (
        "A-min-ej3",
        "A-min + ejemplos V3",
        "Tres ejemplos con contexto",
        FewshotVariant.V3,
    )


@register("A-min-ej1v")
class AMinEj1V(AMinEj1):
    name, label, description, with_values = (
        "A-min-ej1v",
        "A-min + ejemplos V1 + valores",
        "V1 con búsqueda de valores",
        True,
    )


@register("A-min-ej2v")
class AMinEj2V(AMinEj2):
    name, label, description, with_values = (
        "A-min-ej2v",
        "A-min + ejemplos V2 + valores",
        "V2 con búsqueda de valores",
        True,
    )


@register("A-min-ej3v")
class AMinEj3V(AMinEj3):
    name, label, description, with_values = (
        "A-min-ej3v",
        "A-min + ejemplos V3 + valores",
        "V3 con búsqueda de valores",
        True,
    )


class _AMinStateEj(AMinStateKeepColumns):
    sprint = "S4c"
    version = "1"
    variant: FewshotVariant
    full_class: type[_AMinEj]

    def __init__(
        self,
        client: LLMClient,
        root: Path | str | None = None,
        *,
        bank: ExampleBank | None = None,
        embedder: Embedder | None = None,
        source: CandidateSource | None = None,
        executor: Executor | None = None,
        schema_of: Callable[[str], DbSchema] | None = None,
    ) -> None:
        schema_of = schema_of or partial(get_schema, root=root)
        retriever = _retriever(bank, embedder, self.variant)
        cache: RetrievalCache = {}
        full = self.full_class(client, root, executor=executor, schema_of=schema_of, retriever=retriever, cache=cache)
        super().__init__(client, root, source=source, full=full, executor=executor, schema_of=schema_of)
        original = self.inner
        self.fewshot_inner = FewshotWrapper(original, client, retriever, full.fixer_for, cache)
        self.inner = self.fewshot_inner  # type: ignore[assignment]
        frozen_state = _sha(original.prompt_sha256 + full.base_prompt_sha256 + _EMBEDDING_FINGERPRINT)
        self.prompt_sha256 = _sha(frozen_state + module_hash(retriever.bank.sha256))

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        out = super().answer(turn_input)
        if "escalated" in out.details.get("agentic", {}):
            full = cast(_AMinEj, self.full)
            if full.last_fewshot is not None:
                out.details["fewshot"]["value_fixes"].extend(full.last_fewshot["value_fixes"])
                out.details["fewshot"]["latency_ms"] += full.last_fewshot["latency_ms"]
        return out


@register("A-min-estado-col-ej1")
class AMinStateEj1(_AMinStateEj):
    name, label, description, variant, full_class = (
        "A-min-estado-col-ej1",
        "A-min + estado col. + ejemplos V1",
        "Estado con V1",
        FewshotVariant.V1,
        AMinEj1,
    )


@register("A-min-estado-col-ej2")
class AMinStateEj2(_AMinStateEj):
    name, label, description, variant, full_class = (
        "A-min-estado-col-ej2",
        "A-min + estado col. + ejemplos V2",
        "Estado con V2",
        FewshotVariant.V2,
        AMinEj2,
    )


@register("A-min-estado-col-ej3")
class AMinStateEj3(_AMinStateEj):
    name, label, description, variant, full_class = (
        "A-min-estado-col-ej3",
        "A-min + estado col. + ejemplos V3",
        "Estado con V3",
        FewshotVariant.V3,
        AMinEj3,
    )


@register("A-min-estado-col-ej1v")
class AMinStateEj1V(AMinStateEj1):
    name, label, description, full_class = (
        "A-min-estado-col-ej1v",
        "A-min + estado col. + ejemplos V1 + valores",
        "Estado con V1 y valores",
        AMinEj1V,
    )


@register("A-min-estado-col-ej2v")
class AMinStateEj2V(AMinStateEj2):
    name, label, description, full_class = (
        "A-min-estado-col-ej2v",
        "A-min + estado col. + ejemplos V2 + valores",
        "Estado con V2 y valores",
        AMinEj2V,
    )


@register("A-min-estado-col-ej3v")
class AMinStateEj3V(AMinStateEj3):
    name, label, description, full_class = (
        "A-min-estado-col-ej3v",
        "A-min + estado col. + ejemplos V3 + valores",
        "Estado con V3 y valores",
        AMinEj3V,
    )
