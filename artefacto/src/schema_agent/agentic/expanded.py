"""A-min-estado-esq: A-min-estado con la corrección sobre el esquema completo (005, exploración tras la compuerta).

El análisis posterior de la confirmación en n100 (research.md, R12) muestra que toda la pérdida de EX t ≥ 2 de
A-min-estado viene de turnos con una tabla necesaria fuera del subesquema, y que la corrección no la recupera porque ve
el mismo subesquema. Esta variante solo cambia eso: la generación es la de A-min-estado (C-min, subesquema y bloque de
estado) y, cuando hay corrección (error, tiempo agotado o resultado vacío), su *prompt* parte del de A0 sobre el esquema
completo, el mismo que ve la corrección de A-min. A-min y A-min-estado, congeladas por el registro previo, no cambian.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from schema_agent.agentic.config import AgenticConfig, SqliteExecutor, _extractor_in
from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS, SEPARATOR, CorrectionPrompt
from schema_agent.agentic.graph import Executor, GraphDeps, build_graph
from schema_agent.agentic.steps import MISSING_SQL_MESSAGE, AgenticTurn, Attempt, trigger_of
from schema_agent.agentic.types import FinalReason
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import Configuration, register
from schema_agent.configs.stateful import CMin
from schema_agent.context.candidates import CandidateSource
from schema_agent.context.views import RestrictedSchemaView, SchemaView
from schema_agent.data.schema import DbSchema, get_schema
from schema_agent.llm.client import BudgetExceeded, LLMClient
from schema_agent.models import ConfigOutput, Execution, TurnInput
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams
from schema_agent.state.types import ParseStatus


@register("A-min-estado-esq")
class AMinStateFullCorrection(AgenticConfig):
    name = "A-min-estado-esq"
    label = "A-min + estado + esq."
    description = "A-min-estado cuya corrección recibe el esquema completo, como la de A-min (exploración de 005)"
    sprint = "S4"

    def __init__(
        self,
        client: LLMClient,
        root: Path | str | None = None,
        *,
        inner: CMin | None = None,
        executor: Executor | None = None,
        corrector: CorrectionPrompt | None = None,
        extractor_for: Callable[[str], SqlElementExtractor] | None = None,
    ) -> None:
        """`inner`, `executor`, `corrector` y `extractor_for` solo se inyectan en las pruebas."""
        inner = inner or CMin(client=client, schema_of=partial(get_schema, root=root))
        executor = executor or SqliteExecutor(root)
        super().__init__(
            inner, client, executor, corrector, extractor_for=extractor_for or partial(_extractor_in, root)
        )
        self.full = ConfigA0(client)
        self.prompt_sha256 = hashlib.sha256(
            (inner.prompt_sha256 + self.corrector.sha256 + self.full.prompt_sha256).encode("utf-8")
        ).hexdigest()
        # Mismo grafo; solo cambia el *prompt* base de la corrección (el de A0, con el esquema completo del turno).
        self._graph = build_graph(
            GraphDeps(
                generate=inner.answer,
                prompt=self.full.build_prompt,
                client=client,
                executor=executor,
                corrector=self.corrector,
                parse_ok=self._parse_ok,
            )
        )

    def correction_prompt_bound(self, ti: TurnInput) -> str:
        """La cota de la corrección usa el *prompt* de A0 (esquema completo), no el de la generación."""
        return self.full.build_prompt(ti) + SEPARATOR + self.corrector.empty_block()

    def _reserve(self, ti: TurnInput) -> None:
        """Como en A-min-estado, pero la corrección se cuenta con el esquema completo."""
        c = self.client
        if c.budget_usd is None:
            return
        if self._block_tokens is None:
            self._block_tokens = c.count_tokens_retrying(SEPARATOR + self.corrector.empty_block())
        generation = c.count_tokens_retrying(self.build_prompt(ti))
        window = c.context_window()
        if window is not None and generation > window:
            return
        correction = c.count_tokens_retrying(self.full.build_prompt(ti)) + self._block_tokens
        correction += CORRECTION_ALLOWANCE_TOKENS
        needed = c.max_call_cost_usd(generation) + c.max_call_cost_usd(correction)
        if c.spent_usd + needed > c.budget_usd:
            raise BudgetExceeded(c.spent_usd, needed, c.budget_usd)


AMPLIFIED_PARAMS_PATH = DEFAULT_PARAMS_PATH.with_name("estado_amp.toml")


@register("A-min-estado-amp")
class AMinStateAmplified(AMinStateFullCorrection):
    """A-min-estado-esq con un subesquema más amplio: vecinas a profundidad 2 y 5 candidatas léxicas (R14)."""

    name = "A-min-estado-amp"
    label = "A-min + estado amp."
    description = "A-min-estado-esq con vecinas a profundidad 2 y 5 candidatas léxicas (exploración de 005)"

    def __init__(self, client: LLMClient, root: Path | str | None = None) -> None:
        params = StateParams.load(AMPLIFIED_PARAMS_PATH)
        inner = CMin(client=client, params=params, schema_of=partial(get_schema, root=root))
        super().__init__(client, root, inner=inner)


EMBED_BUDGET_USD = 0.05  # cota aparte para los embeddings de una ejecución (R16); el cliente de generación no los ve


@register("A-min-estado-emb")
class AMinStateEscalation(Configuration):
    """A-min-estado con candidatas por *embeddings* y escalado al esquema completo (R16).

    Genera como C-min, pero con las tres tablas más similares por *embeddings* en lugar de las léxicas (R15). Ejecuta
    el SQL; si da error, se agota el tiempo o devuelve cero filas, descarta ese intento y responde el turno con A-min
    completo (A0 sobre el esquema completo y, si hace falta, su corrección). No hay corrección sobre el subesquema.
    """

    name = "A-min-estado-emb"
    label = "A-min + estado emb."
    description = "C-min con candidatas por embeddings; si falla o queda vacío, A-min sobre el esquema completo (005)"
    version = "1"
    sprint = "S4"
    uses_predicted_sql = True
    params_path = DEFAULT_PARAMS_PATH

    def __init__(
        self,
        client: LLMClient,
        root: Path | str | None = None,
        *,
        source: CandidateSource | None = None,
        full: AgenticConfig | None = None,
        executor: Executor | None = None,
        schema_of: Callable[[str], DbSchema] | None = None,
    ) -> None:
        """`source`, `full`, `executor` y `schema_of` solo se inyectan en las pruebas."""
        from schema_agent.agentic.config import AMin
        from schema_agent.paths import RUNS
        from schema_agent.posthoc.embeddings import CachedEmbedder, EmbeddingCandidates, gemini_call

        self.client = client
        if source is None:
            self.embedder = CachedEmbedder(gemini_call(), RUNS / "embeddings.jsonl", EMBED_BUDGET_USD)
            source = EmbeddingCandidates(self.embedder)
        params = StateParams.load(self.params_path)
        schema_of = schema_of or partial(get_schema, root=root)
        self.inner = _CMinWith(source, client=client, params=params, schema_of=schema_of)
        self.full = full or AMin(client, root)
        self.executor = executor or SqliteExecutor(root)
        self._extractor_for: Callable[[str], SqlElementExtractor] = _schema_extractor(schema_of)
        self.params_sha256 = self.inner.params_sha256
        self.prompt_sha256 = hashlib.sha256(
            (self.inner.prompt_sha256 + self.full.prompt_sha256 + "embeddings:gemini-embedding-001:768").encode()
        ).hexdigest()
        self.deps = self.full.deps

    def start_dialogue(self, db_id: str) -> None:
        self.inner.start_dialogue(db_id)
        self.full.start_dialogue(db_id)

    def build_prompt(self, ti: TurnInput) -> str:
        return self.inner.build_prompt(ti)

    def correction_prompt_bound(self, ti: TurnInput) -> str:
        """Cota del escalado: el *prompt* de A0 más el bloque de corrección de A-min."""
        return self.full.correction_prompt_bound(ti)

    correction_allowance_tokens = CORRECTION_ALLOWANCE_TOKENS

    def _reserve(self, ti: TurnInput) -> None:
        """El límite debe cubrir la generación y el escalado completo (generación y corrección de A-min)."""
        c = self.client
        if c.budget_usd is None:
            return
        generation = c.count_tokens_retrying(self.build_prompt(ti))
        full = c.count_tokens_retrying(self.full.build_prompt(ti))
        correction = c.count_tokens_retrying(self.full.correction_prompt_bound(ti)) + CORRECTION_ALLOWANCE_TOKENS
        needed = sum(c.max_call_cost_usd(t) for t in (generation, full, correction))
        if c.spent_usd + needed > c.budget_usd:
            raise BudgetExceeded(c.spent_usd, needed, c.budget_usd)

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        self._reserve(turn_input)
        out = self.inner.answer(turn_input)
        db_id, sql = turn_input.db_id, out.sql
        if sql.strip():
            parse_ok = self._extractor_for(db_id).extract(sql).parse_status is ParseStatus.OK
            first = Attempt(sql, self.executor(db_id, sql), parse_ok)
        else:
            first = Attempt(sql, Execution(ok=False, error=MISSING_SQL_MESSAGE), False)
        trigger = trigger_of(first.execution, sql)
        if trigger is None:
            turn = AgenticTurn(first, None, sql, FinalReason.FIRST_OK).to_dict()
            return ConfigOutput(sql, out.raw_response, list(out.llm_calls), {**out.details, "agentic": turn})
        full = self.full.answer(turn_input)
        agentic = {
            **full.details["agentic"],
            "escalated": {"trigger": trigger.value, "first": first.to_dict()},
        }
        return ConfigOutput(
            full.sql, full.raw_response, [*out.llm_calls, *full.llm_calls], {**out.details, "agentic": agentic}
        )


@register("A-min-estado-col")
class AMinStateKeepColumns(AMinStateEscalation):
    """A-min-estado-emb con otra instrucción del bloque de estado: conservar las columnas anteriores cuando la pregunta
    se refiere a los mismos elementos (R18)."""

    name = "A-min-estado-col"
    label = "A-min + estado col."
    description = "A-min-estado-emb con la instrucción de conservar las columnas anteriores (exploración de 005)"
    params_path = DEFAULT_PARAMS_PATH.with_name("estado_col.toml")


class _CMinWith(CMin):
    """C-min con otra fuente de candidatas; el resto, igual que la congelada."""

    def __init__(self, source: CandidateSource, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._source = source

    def schema_view(self) -> SchemaView:
        p = self.params
        return RestrictedSchemaView(self._source, p.neighbour_depth, p.candidates_k, p.fallback)


def _schema_extractor(schema_of: Callable[[str], DbSchema]) -> Callable[[str], SqlElementExtractor]:
    def make(db_id: str) -> SqlElementExtractor:
        return SqlElementExtractor(schema_of(db_id))

    return make
