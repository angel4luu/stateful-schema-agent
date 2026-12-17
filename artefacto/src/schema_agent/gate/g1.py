"""G1 sin modelo (R8, SC-006): comprobación del mecanismo del estado y del subesquema restringido.

- **G1(a) corrección:** con el SQL de referencia como historial, el estado antes del turno t contiene todo elemento
  necesario de SQL_t que apareció en SQL_{t−j} con j ≤ θ + 1 sin un reinicio posterior; debe dar 100 %.
- **Cobertura y margen de recuperación** con un historial predicho (solo se reportan).
- **Recuerdo de tablas:** turnos t ≥ 2 en que el subesquema restringido contiene todas las tablas del SQL de referencia;
  con el subesquema registrado de C-min es G1(b) (≥ 95 %); con el historial de referencia, un diagnóstico.

Usa `StateTracker` y las vistas de `context/` sin duplicar su lógica; los elementos necesarios se extraen con el mismo
`SqlElementExtractor`, solo fuera de línea.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from schema_agent.context.views import RestrictedSchema, SchemaView
from schema_agent.data.schema import DbSchema
from schema_agent.models import Dialogue
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.state import ItemId, StateTimeline, StateTracker, elements_by_id, sort_key
from schema_agent.state.types import ParseStatus

TrackerFactory = Callable[[DbSchema], StateTracker]


def _pct(part: int, whole: int) -> float:
    return 100.0 * part / whole if whole else 100.0


def _item_dict(item: ItemId) -> dict[str, Any]:
    kind, key = item
    return {"kind": kind.value, "key": key if isinstance(key, str) else list(key)}


@dataclass(frozen=True, slots=True)
class MissingItem:
    dialogue_index: int
    turn: int
    item: ItemId

    def to_dict(self) -> dict[str, Any]:
        return {"dialogue_index": self.dialogue_index, "turn": self.turn, **_item_dict(self.item)}


@dataclass(frozen=True, slots=True)
class CorrectnessResult:
    """G1(a): elementos esperados en el estado y cuántos están."""

    expected: int
    present: int
    missing: tuple[MissingItem, ...]

    @property
    def pct(self) -> float:
        return _pct(self.present, self.expected)

    def to_dict(self) -> dict[str, Any]:
        return {
            "expected": self.expected,
            "present": self.present,
            "pct": round(self.pct, 4),
            "missing": [m.to_dict() for m in self.missing],
        }


@dataclass(frozen=True, slots=True)
class CoverageResult:
    """Con historial predicho: elementos heredados (necesarios en t y presentes en alguna referencia anterior) que el
    estado contiene, y margen de recuperación (necesarios ausentes de SQL_{t−1} predicho que el estado conserva)."""

    inherited: int
    covered: int
    recovery_turns: int
    recovery_elements: int

    @property
    def pct(self) -> float:
        return _pct(self.covered, self.inherited)

    def to_dict(self) -> dict[str, Any]:
        return {
            "inherited": self.inherited,
            "covered": self.covered,
            "pct": round(self.pct, 4),
            "recovery_turns": self.recovery_turns,
            "recovery_elements": self.recovery_elements,
        }


@dataclass(frozen=True, slots=True)
class IncompleteTurn:
    dialogue_index: int
    turn: int
    tables: tuple[str, ...]  # tablas necesarias que faltan

    def to_dict(self) -> dict[str, Any]:
        return {"dialogue_index": self.dialogue_index, "turn": self.turn, "missing_tables": list(self.tables)}


@dataclass(frozen=True, slots=True)
class RecallResult:
    """Turnos t ≥ 2 (con referencia analizable) cuyo subesquema contiene todas las tablas necesarias."""

    turns: int
    complete: int
    incomplete: tuple[IncompleteTurn, ...]

    @property
    def pct(self) -> float:
        return _pct(self.complete, self.turns)

    def to_dict(self) -> dict[str, Any]:
        return {
            "turns": self.turns,
            "complete": self.complete,
            "pct": round(self.pct, 4),
            "incomplete": [i.to_dict() for i in self.incomplete],
        }


@dataclass(frozen=True, slots=True)
class DependencyResult:
    """Con el SQL de referencia: elementos necesarios en t ≥ 2 que ya aparecieron antes (heredados), cuántos están en
    SQL_{t−1} y cuántos solo en un turno anterior, con la distancia t − u de su último uso (diagnóstico para θ)."""

    turns: int
    inherited: int
    in_previous: int
    earlier_only: int
    earlier_only_turns: int
    distances: Mapping[int, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "turns": self.turns,
            "inherited": self.inherited,
            "in_previous": self.in_previous,
            "earlier_only": self.earlier_only,
            "earlier_only_pct": round(_pct(self.earlier_only, self.inherited), 4),
            "earlier_only_turns": self.earlier_only_turns,
            "distances": {str(k): v for k, v in sorted(self.distances.items())},
        }


class _Reference:
    """Elementos del SQL de referencia de un diálogo, extraídos una vez."""

    def __init__(self, dialogue: Dialogue, extractor: SqlElementExtractor) -> None:
        self.elements = [extractor.extract(sql) for sql in dialogue.gold_sql]
        self.ids = [set(elements_by_id(e)) if e.parse_status is ParseStatus.OK else set() for e in self.elements]

    def parsed(self, turn: int) -> bool:
        return self.elements[turn - 1].parse_status is ParseStatus.OK

    def needed(self, turn: int) -> set[ItemId]:
        return self.ids[turn - 1]

    def last_seen(self, item: ItemId, turn: int) -> int | None:
        """Último turno u < `turn` cuyo SQL de referencia contiene el elemento."""
        return next((u for u in range(turn - 1, 0, -1) if item in self.ids[u - 1]), None)


class MechanismCheck:
    def __init__(self, schema_of: Callable[[str], DbSchema], theta: int, tracker: TrackerFactory | None = None) -> None:
        self._schema_of = schema_of
        self._theta = theta
        self._tracker: TrackerFactory = tracker or (lambda s: StateTracker(SqlElementExtractor(s), theta))

    def _prepare(self, dialogue: Dialogue, history: Sequence[str]) -> tuple[DbSchema, _Reference, StateTimeline]:
        schema = self._schema_of(dialogue.db_id)
        reference = _Reference(dialogue, SqlElementExtractor(schema))
        timeline = self._tracker(schema).replay(list(history)[: dialogue.n_turns - 1])
        return schema, reference, timeline

    def correctness(self, dialogues: Iterable[Dialogue]) -> CorrectnessResult:
        expected = present = 0
        missing: list[MissingItem] = []
        for d in dialogues:
            _, ref, tl = self._prepare(d, d.gold_sql)
            for t in range(2, d.n_turns + 1):
                if not ref.parsed(t):
                    continue
                state = tl.states[t - 1]
                for item in sorted(ref.needed(t), key=sort_key):
                    u = ref.last_seen(item, t)
                    if u is None or t - u > self._theta + 1:
                        continue
                    if any(tl.traces[v - 1].reset for v in range(u + 1, t)):
                        continue
                    expected += 1
                    if item in state.items:
                        present += 1
                    else:
                        missing.append(MissingItem(d.index, t, item))
        return CorrectnessResult(expected, present, tuple(missing))

    def coverage(self, pairs: Iterable[tuple[Dialogue, Sequence[str]]]) -> CoverageResult:
        inherited = covered = recovery_turns = recovery_elements = 0
        for d, predicted in pairs:
            schema, ref, tl = self._prepare(d, predicted)
            extractor = SqlElementExtractor(schema)
            for t in range(2, d.n_turns + 1):
                if not ref.parsed(t):
                    continue
                state = tl.states[t - 1]
                needed = ref.needed(t)
                earlier = set().union(*ref.ids[: t - 1])
                inh = needed & earlier
                inherited += len(inh)
                covered += len(inh & state.items.keys())
                prev = extractor.extract(predicted[t - 2])
                prev_ids = set(elements_by_id(prev)) if prev.parse_status is ParseStatus.OK else set()
                recovered = {i for i in needed if i in state.items and i not in prev_ids}
                recovery_turns += bool(recovered)
                recovery_elements += len(recovered)
        return CoverageResult(inherited, covered, recovery_turns, recovery_elements)

    def table_recall(self, pairs: Iterable[tuple[Dialogue, Sequence[RestrictedSchema | None]]]) -> RecallResult:
        """`restricted[t−1]` = subesquema del turno t (None = sin restricción registrada)."""
        turns = complete = 0
        incomplete: list[IncompleteTurn] = []
        for d, restricted in pairs:
            ref = _Reference(d, SqlElementExtractor(self._schema_of(d.db_id)))
            for t in range(2, d.n_turns + 1):
                if not ref.parsed(t):
                    continue
                turns += 1
                needed = ref.elements[t - 1].tables
                rs = restricted[t - 1]
                if rs is None or rs.contains(needed):
                    complete += 1
                else:
                    incomplete.append(IncompleteTurn(d.index, t, tuple(sorted(needed - rs.tables.keys()))))
        return RecallResult(turns, complete, tuple(incomplete))

    def reference_dependency(self, dialogues: Iterable[Dialogue]) -> DependencyResult:
        turns = inherited = in_previous = earlier_only = earlier_only_turns = 0
        distances: Counter[int] = Counter()
        for d in dialogues:
            ref = _Reference(d, SqlElementExtractor(self._schema_of(d.db_id)))
            for t in range(2, d.n_turns + 1):
                if not ref.parsed(t):
                    continue
                turns += 1
                inh = ref.needed(t) & set().union(*ref.ids[: t - 1])
                previous = inh & ref.needed(t - 1)
                skipped = inh - previous
                inherited += len(inh)
                in_previous += len(previous)
                earlier_only += len(skipped)
                earlier_only_turns += bool(skipped)
                for item in skipped:
                    u = ref.last_seen(item, t)
                    if u is not None:
                        distances[t - u] += 1
        return DependencyResult(turns, inherited, in_previous, earlier_only, earlier_only_turns, dict(distances))

    def restricted_recall(self, dialogues: Iterable[Dialogue], view: SchemaView) -> RecallResult:
        """Recuerdo de tablas con el historial de referencia y la vista dada (diagnóstico; no es G1(b))."""
        pairs = []
        for d in dialogues:
            schema, _, tl = self._prepare(d, d.gold_sql)
            restricted = [
                view.build(schema, tl.states[t - 1].active_tables, d.questions[t - 1]).restricted
                for t in range(1, d.n_turns + 1)
            ]
            pairs.append((d, restricted))
        return self.table_recall(pairs)
