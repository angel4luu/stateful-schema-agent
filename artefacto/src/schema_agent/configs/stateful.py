"""Configuraciones con estado de S2: B1-min, B2-min y C-min (R3–R5, R14; contracts/configuracion.md).

`StatefulConfig.answer()` es un método plantilla: vista de elementos → `StateRenderer` → vista del esquema → *prompt*
→ una llamada → `details`. Cada subclase solo declara sus dos estrategias, de modo que la diferencia de un paso de la
ablación se lee en el código:

| Clase | Vista de elementos | Vista del esquema |
|---|---|---|
| `B1Min` | `CarryOverView` (SQL_t−1, sin memoria) | `ActiveFirstSchemaView` |
| `B2Min` | `MemoryView` (estado con origen y edad) | `ActiveFirstSchemaView` |
| `CMin` | `MemoryView` | `RestrictedSchemaView(LexicalCandidates)` |

Sin estado interno: el estado se recalcula en cada turno desde el historial predicho (`previous_predicted_sql`), de modo
que reanudar a mitad de diálogo da el mismo estado (FR-021). Nunca recibe el SQL de referencia.
"""

from __future__ import annotations

import hashlib
from abc import abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from schema_agent.configs.a0 import previous_sql
from schema_agent.configs.base import Configuration, register
from schema_agent.configs.p import extract_sql, numbered
from schema_agent.context.candidates import LexicalCandidates
from schema_agent.context.views import ActiveFirstSchemaView, RestrictedSchemaView, SchemaView
from schema_agent.data.schema import DbSchema, get_schema
from schema_agent.llm.client import LLMClient
from schema_agent.models import ConfigOutput, TurnInput
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import StateParams
from schema_agent.state.render import StateRenderer
from schema_agent.state.state import SchemaState, StateTracker, Trace
from schema_agent.state.types import ParseStatus

TEMPLATE_PATH = Path(__file__).parent / "prompts" / "estado.txt"


@dataclass(frozen=True, slots=True)
class ElementSnapshot:
    """Elementos que ve el modelo en el turno: el estado (o el arrastre de SQL_t−1) y lo que va a `details`."""

    state: SchemaState
    prev_parse_status: ParseStatus | None
    memory: bool
    trace: Trace | None = None

    def details(self) -> dict[str, Any]:
        out: dict[str, Any] = {"prev_parse_status": self.prev_parse_status.value if self.prev_parse_status else None}
        if self.memory:
            out["state"] = self.state.to_dict()
            out["trace"] = self.trace.to_dict() if self.trace else None
        return out


class ElementView(Protocol):
    def view(self, history: Sequence[str]) -> ElementSnapshot: ...


class CarryOverView:
    """B1-min: solo los elementos de SQL_t−1, sin origen ni edad (sin memoria)."""

    def __init__(self, extractor: SqlElementExtractor, theta: int) -> None:
        self._extractor = extractor
        self._theta = theta

    def view(self, history: Sequence[str]) -> ElementSnapshot:
        if not history:
            return ElementSnapshot(SchemaState.empty(), None, memory=False)
        elements = self._extractor.extract(history[-1])
        state, _ = SchemaState.empty().apply(elements, len(history), self._theta)
        return ElementSnapshot(state, elements.parse_status, memory=False)


class MemoryView:
    """B2-min y C-min: el estado tras SQL_1..SQL_{t−1}, con origen y edad, y la traza de la última transición."""

    def __init__(self, tracker: StateTracker) -> None:
        self._tracker = tracker

    def view(self, history: Sequence[str]) -> ElementSnapshot:
        timeline = self._tracker.replay(history)
        trace = timeline.traces[-1] if timeline.traces else None
        return ElementSnapshot(timeline.final, trace.parse_status if trace else None, memory=True, trace=trace)


class StatefulConfig(Configuration):
    """Plantilla común; las subclases declaran `element_view` y `schema_view`."""

    version = "1"
    sprint = "S2"
    uses_predicted_sql = True

    def __init__(
        self,
        client: LLMClient,
        params: StateParams | None = None,
        schema_of: Callable[[str], DbSchema] = get_schema,
    ) -> None:
        self.client = client
        self.params = params or StateParams.load()
        self.params_sha256 = self.params.sha256
        self.template = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.prompt_sha256 = hashlib.sha256(self.template.encode("utf-8")).hexdigest()
        self._schema_of = schema_of
        self._renderer = StateRenderer(self.params)

    @abstractmethod
    def element_view(self, schema: DbSchema) -> ElementView:
        """Estrategia de elementos: qué parte del historial predicho ve el modelo."""

    @abstractmethod
    def schema_view(self) -> SchemaView:
        """Estrategia de esquema: qué DDL ve el modelo."""

    def start_dialogue(self, db_id: str) -> None:
        """Solo carga el esquema (en caché); el estado se recalcula en cada turno."""
        self._schema_of(db_id)

    def _prepare(self, ti: TurnInput) -> tuple[str, dict[str, Any]]:
        schema = self._schema_of(ti.db_id)
        snapshot = self.element_view(schema).view(ti.previous_predicted_sql)
        block = self._renderer.render(snapshot.state, with_memory=snapshot.memory)
        context = self.schema_view().build(schema, snapshot.state.active_tables, ti.question)
        prompt = self.template.format(
            schema=context.ddl,
            previous_questions=numbered(ti.previous_questions),
            previous_sql=previous_sql(ti),
            state_section=f"{block}\n\n" if block else "",
            question=ti.question,
        )
        details = {**snapshot.details(), "state_block": block}
        if context.restricted is not None:
            details["restricted"] = context.restricted.to_dict()
        return prompt, details

    def build_prompt(self, ti: TurnInput) -> str:
        return self._prepare(ti)[0]

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        prompt, details = self._prepare(turn_input)
        text, call = self.client.generate(prompt)
        return ConfigOutput(sql=extract_sql(text), raw_response=text, llm_calls=[call], details=details)


@register("B1-min")
class B1Min(StatefulConfig):
    name = "B1-min"
    label = "B1-min"
    description = "A0 + elementos de SQL_t−1 en el bloque de estado, sin memoria"

    def element_view(self, schema: DbSchema) -> ElementView:
        return CarryOverView(SqlElementExtractor(schema), self.params.theta)

    def schema_view(self) -> SchemaView:
        return ActiveFirstSchemaView()


@register("B2-min")
class B2Min(StatefulConfig):
    name = "B2-min"
    label = "B2-min"
    description = "A0 + estado del esquema con memoria de varios turnos (origen y edad)"

    def element_view(self, schema: DbSchema) -> ElementView:
        return MemoryView(StateTracker(SqlElementExtractor(schema), self.params.theta))

    def schema_view(self) -> SchemaView:
        return ActiveFirstSchemaView()


@register("C-min")
class CMin(StatefulConfig):
    name = "C-min"
    label = "C-min"
    description = "B2-min + subesquema restringido (estado, vecinas y candidatas léxicas)"

    def element_view(self, schema: DbSchema) -> ElementView:
        return MemoryView(StateTracker(SqlElementExtractor(schema), self.params.theta))

    def schema_view(self) -> SchemaView:
        p = self.params
        return RestrictedSchemaView(LexicalCandidates(), p.neighbour_depth, p.candidates_k, p.fallback)
