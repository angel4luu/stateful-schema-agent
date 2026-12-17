"""Six registered Ag and Ag+E2 configurations with inherited constraints (006)."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import cast

from schema_agent.agentic.config import AgenticConfig, SqliteExecutor
from schema_agent.agentic.expanded import AMinStateKeepColumns
from schema_agent.agentic.graph import Executor
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import register
from schema_agent.context.candidates import CandidateSource
from schema_agent.data.schema import DbSchema, get_schema
from schema_agent.inherit.constraints import ConstraintEnumerator
from schema_agent.inherit.types import InheritVariant
from schema_agent.inherit.wrapper import InheritWrapper, module_hashes
from schema_agent.llm.client import BudgetExceeded, LLMClient
from schema_agent.models import ConfigOutput, TurnInput
from schema_agent.state.elements import SqlElementExtractor

_EMBEDDING_FINGERPRINT = "embeddings:gemini-embedding-001:768"


def _enumerator_for(schema_of: Callable[[str], DbSchema], db_id: str) -> ConstraintEnumerator:
    return ConstraintEnumerator(SqlElementExtractor(schema_of(db_id)))


class _AMinR(AgenticConfig):
    sprint = "S4b"
    version = "1"
    variant: InheritVariant

    def __init__(
        self,
        client: LLMClient,
        root: Path | str | None = None,
        *,
        executor: Executor | None = None,
        schema_of: Callable[[str], DbSchema] | None = None,
    ) -> None:
        schema_of = schema_of or partial(get_schema, root=root)
        inner = InheritWrapper(ConfigA0(client), client, self.variant, partial(_enumerator_for, schema_of))
        self.inherit_inner = inner
        super().__init__(
            inner,
            client,
            executor or SqliteExecutor(root),
            extractor_for=lambda db_id: SqlElementExtractor(schema_of(db_id)),
        )
        self.base_prompt_sha256 = hashlib.sha256(
            (inner.inner.prompt_sha256 + self.corrector.sha256).encode()
        ).hexdigest()
        self.prompt_sha256 = hashlib.sha256(
            (self.base_prompt_sha256 + module_hashes(self.variant)).encode()
        ).hexdigest()

    def _reserve(self, ti: TurnInput) -> None:
        c = self.client
        if c.budget_usd is None:
            return
        if self._block_tokens is None:
            from schema_agent.agentic.corrector import SEPARATOR

            self._block_tokens = c.count_tokens_retrying(SEPARATOR + self.corrector.empty_block())
        from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS

        generation = c.count_tokens_retrying(self.build_prompt(ti))
        window = c.context_window()
        if window is not None and generation > window:
            return
        correction = generation + self._block_tokens + CORRECTION_ALLOWANCE_TOKENS
        needed = c.max_call_cost_usd(generation) + c.max_call_cost_usd(correction)
        decision_prompt = self.inherit_inner.decision_prompt_bound(ti)
        if decision_prompt is not None:
            needed += c.max_call_cost_usd(c.count_tokens_retrying(decision_prompt))
        if c.spent_usd + needed > c.budget_usd:
            raise BudgetExceeded(c.spent_usd, needed, c.budget_usd)


@register("A-min-r1")
class AMinR1(_AMinR):
    name = "A-min-r1"
    label = "A-min + R1"
    description = "A-min con restricciones heredadas V1"
    variant = InheritVariant.V1


@register("A-min-r2")
class AMinR2(_AMinR):
    name = "A-min-r2"
    label = "A-min + R2"
    description = "A-min con restricciones heredadas V2"
    variant = InheritVariant.V2


@register("A-min-r3")
class AMinR3(_AMinR):
    name = "A-min-r3"
    label = "A-min + R3"
    description = "A-min con restricciones heredadas V3"
    variant = InheritVariant.V3


class _AMinStateR(AMinStateKeepColumns):
    sprint = "S4b"
    version = "1"
    variant: InheritVariant
    full_class: type[_AMinR]

    def __init__(
        self,
        client: LLMClient,
        root: Path | str | None = None,
        *,
        source: CandidateSource | None = None,
        executor: Executor | None = None,
        schema_of: Callable[[str], DbSchema] | None = None,
    ) -> None:
        schema_of = schema_of or partial(get_schema, root=root)
        full = self.full_class(client, root, executor=executor, schema_of=schema_of)
        super().__init__(client, root, source=source, full=full, executor=executor, schema_of=schema_of)
        original = self.inner
        self.inherit_inner = InheritWrapper(
            original,
            client,
            self.variant,
            partial(_enumerator_for, schema_of),
            cache=cast(InheritWrapper, full.inner).cache,
        )
        self.inner = self.inherit_inner  # type: ignore[assignment]
        baseline = hashlib.sha256(
            (original.prompt_sha256 + full.base_prompt_sha256 + _EMBEDDING_FINGERPRINT).encode()
        ).hexdigest()
        self.prompt_sha256 = hashlib.sha256((baseline + module_hashes(self.variant)).encode()).hexdigest()

    def _reserve(self, ti: TurnInput) -> None:
        c = self.client
        if c.budget_usd is None:
            return
        from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS

        generation = c.count_tokens_retrying(self.build_prompt(ti))
        full = c.count_tokens_retrying(self.full.build_prompt(ti))
        correction = c.count_tokens_retrying(self.full.correction_prompt_bound(ti)) + CORRECTION_ALLOWANCE_TOKENS
        needed = sum(c.max_call_cost_usd(n) for n in (generation, full, correction))
        decision_prompt = self.inherit_inner.decision_prompt_bound(ti)
        if decision_prompt is not None:
            needed += c.max_call_cost_usd(c.count_tokens_retrying(decision_prompt))
        if c.spent_usd + needed > c.budget_usd:
            raise BudgetExceeded(c.spent_usd, needed, c.budget_usd)

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        out = super().answer(turn_input)
        if "escalated" in out.details.get("agentic", {}) and "inherit" in out.details:
            # El respaldo lee la decisión de la caché (R6): se conserva el registro del primer intento, que guarda la
            # llamada de decisión, y se marca que el respaldo la reutilizó.
            out.details["inherit"] = {**out.details["inherit"], "reused": True}
        return out


@register("A-min-estado-col-r1")
class AMinStateR1(_AMinStateR):
    name = "A-min-estado-col-r1"
    label = "A-min + estado col. + R1"
    description = "A-min-estado-col con restricciones heredadas V1"
    variant = InheritVariant.V1
    full_class = AMinR1


@register("A-min-estado-col-r2")
class AMinStateR2(_AMinStateR):
    name = "A-min-estado-col-r2"
    label = "A-min + estado col. + R2"
    description = "A-min-estado-col con restricciones heredadas V2"
    variant = InheritVariant.V2
    full_class = AMinR2


@register("A-min-estado-col-r3")
class AMinStateR3(_AMinStateR):
    name = "A-min-estado-col-r3"
    label = "A-min + estado col. + R3"
    description = "A-min-estado-col con restricciones heredadas V3"
    variant = InheritVariant.V3
    full_class = AMinR3
