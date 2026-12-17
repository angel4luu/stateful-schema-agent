"""A-min y A-min-estado: una configuración de una llamada de 003 envuelta en el grafo agéntico (R1, R5, R12).

`AgenticConfig` cumple el contrato `Configuration` de 002 sin cambiarlo: el arnés no sabe que el turno tiene uno o dos
pasos. A-min envuelve A0 y A-min-estado envuelve C-min, ambas congeladas, de modo que los dos brazos agénticos solo
difieren en lo que difieren A0 y C-min (FR-003).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from importlib.metadata import version
from pathlib import Path
from typing import Any, Protocol

from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS, SEPARATOR, CorrectionPrompt
from schema_agent.agentic.graph import RECURSION_LIMIT, Executor, GraphDeps, build_graph
from schema_agent.agentic.types import FinalReason
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import Configuration, register
from schema_agent.configs.stateful import CMin
from schema_agent.data.schema import get_schema
from schema_agent.data.sparc import db_path
from schema_agent.harness.sql_exec import TIMEOUT_S, execute
from schema_agent.llm.client import BudgetExceeded, LLMClient
from schema_agent.models import ConfigOutput, Execution, TurnInput
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.types import ParseStatus

EXECUTION_TIMEOUT_S = TIMEOUT_S  # el mismo límite que la evaluación (R3)


class SingleCallConfig(Protocol):
    """Lo que el envoltorio usa de A0 o C-min."""

    prompt_sha256: str
    params_sha256: str

    def start_dialogue(self, db_id: str) -> None: ...
    def build_prompt(self, ti: TurnInput) -> str: ...
    def answer(self, turn_input: TurnInput) -> ConfigOutput: ...


@dataclass(frozen=True, slots=True)
class SqliteExecutor:
    """Ejecutor por defecto: la misma ejecución en solo lectura y el mismo límite que usa el arnés para puntuar."""

    root: Path | str | None = None
    timeout_s: float = EXECUTION_TIMEOUT_S

    def __call__(self, db_id: str, sql: str) -> Execution:
        return execute(db_path(db_id, self.root), sql, timeout_s=self.timeout_s)


def _extractor_in(root: Path | str | None, db_id: str) -> SqlElementExtractor:
    """Extractor del esquema de la base en la raíz de datos (005, R2; `None` = copia de SParC)."""
    return SqlElementExtractor(get_schema(db_id, root))


def _default_extractor(db_id: str) -> SqlElementExtractor:
    return _extractor_in(None, db_id)


class AgenticConfig(Configuration):
    version = "1"
    sprint = "S3"
    uses_predicted_sql = True

    def __init__(
        self,
        inner: SingleCallConfig,
        client: LLMClient,
        executor: Executor | None = None,
        corrector: CorrectionPrompt | None = None,
        extractor_for: Callable[[str], SqlElementExtractor] = _default_extractor,
    ) -> None:
        self.inner = inner
        self.client = client
        self.corrector = corrector or CorrectionPrompt.load()
        self._extractor_for = extractor_for
        self._extractor: SqlElementExtractor | None = None
        self._block_tokens: int | None = None
        self.params_sha256 = inner.params_sha256
        self.prompt_sha256 = hashlib.sha256((inner.prompt_sha256 + self.corrector.sha256).encode("utf-8")).hexdigest()
        self.deps = {"langgraph": version("langgraph")}
        self._graph = build_graph(
            GraphDeps(
                generate=inner.answer,
                prompt=inner.build_prompt,
                client=client,
                executor=executor or SqliteExecutor(),
                corrector=self.corrector,
                parse_ok=self._parse_ok,
            )
        )

    def start_dialogue(self, db_id: str) -> None:
        self.inner.start_dialogue(db_id)
        self._extractor = self._extractor_for(db_id)

    def build_prompt(self, ti: TurnInput) -> str:
        """El *prompt* de generación es el de la configuración envuelta (también para `estimate`)."""
        return self.inner.build_prompt(ti)

    def correction_prompt_bound(self, ti: TurnInput) -> str:
        """*Prompt* de corrección sin SQL ni mensaje; la estimación le suma `correction_allowance_tokens` (R7)."""
        return self.build_prompt(ti) + SEPARATOR + self.corrector.empty_block()

    correction_allowance_tokens = CORRECTION_ALLOWANCE_TOKENS

    def _parse_ok(self, db_id: str, sql: str) -> bool:
        extractor = self._extractor or self._extractor_for(db_id)
        return extractor.extract(sql).parse_status is ParseStatus.OK

    def _reserve(self, ti: TurnInput) -> None:
        """Antes de la primera llamada, el límite debe cubrir la generación y una corrección: así ningún turno se
        queda a medias por el límite de gasto (spec, casos límite; contracts/agentic.md)."""
        c = self.client
        if c.budget_usd is None:
            return
        if self._block_tokens is None:
            self._block_tokens = c.count_tokens_retrying(SEPARATOR + self.corrector.empty_block())
        generation = c.count_tokens_retrying(self.build_prompt(ti))
        window = c.context_window()
        if window is not None and generation > window:
            return  # la generación levanta ContextOverflow sin llamar y el arnés registra el turno (como en A0)
        correction = generation + self._block_tokens + CORRECTION_ALLOWANCE_TOKENS
        needed = c.max_call_cost_usd(generation) + c.max_call_cost_usd(correction)
        if c.spent_usd + needed > c.budget_usd:
            raise BudgetExceeded(c.spent_usd, needed, c.budget_usd)

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        self._reserve(turn_input)
        state = self._graph.invoke({"turn_input": turn_input}, config={"recursion_limit": RECURSION_LIMIT})
        first = state["first_output"]
        turn = state["turn"]
        calls = list(first.llm_calls)
        if "correction_call" in state:
            calls.append(state["correction_call"])
        details: dict[str, Any] = {**first.details, "agentic": turn.to_dict()}
        return ConfigOutput(
            sql=turn.final_sql,
            raw_response=state["correction_text"] if turn.reason is FinalReason.CORRECTED else first.raw_response,
            llm_calls=calls,
            details=details,
        )


@register("A-min")
class AMin(AgenticConfig):
    name = "A-min"
    label = "A-min"
    description = "A0 + ejecución y como máximo una corrección (flujo agéntico mínimo en LangGraph)"

    def __init__(self, client: LLMClient, root: Path | str | None = None) -> None:
        super().__init__(ConfigA0(client), client, SqliteExecutor(root), extractor_for=partial(_extractor_in, root))


@register("A-min-estado")
class AMinState(AgenticConfig):
    name = "A-min-estado"
    label = "A-min + estado"
    description = "C-min + ejecución y como máximo una corrección (estado del esquema dentro del agente)"

    def __init__(self, client: LLMClient, root: Path | str | None = None) -> None:
        inner = CMin(client=client, schema_of=partial(get_schema, root=root))
        super().__init__(inner, client, SqliteExecutor(root), extractor_for=partial(_extractor_in, root))
