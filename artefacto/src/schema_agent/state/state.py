"""Estado explícito del esquema y sus transiciones (R3; modelo de datos de 001).

El estado del turno t es una función pura de los SQL predichos 1..t−1: `StateTracker.replay` parte del estado vacío
y aplica `SchemaState.apply` a cada SQL. Nada se modifica en el sitio (SC-001, FR-021).

Orden de una transición: (1) SQL no analizable o vacío → sin cambios; (2) reinicio si el estado no está vacío y no
comparte tablas con el SQL; (3) añadir y conservar; (4) envejecer; (5) retirar con edad > θ, en cascada con sus tablas.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Any

from schema_agent.state.elements import Elements, SqlElementExtractor
from schema_agent.state.params import THETAS
from schema_agent.state.types import ItemKind, ParseStatus, Role

ItemKey = str | tuple[str, ...]  # tabla | tabla.columna | (tabla.columna, op, literal) | (col_a, col_b)
ItemId = tuple[ItemKind, ItemKey]

_KIND_ORDER = {k: i for i, k in enumerate(ItemKind)}


def sort_key(item_id: ItemId) -> tuple[int, tuple[str, ...]]:
    kind, key = item_id
    return _KIND_ORDER[kind], (key,) if isinstance(key, str) else key


def _sorted(ids: Iterable[ItemId]) -> tuple[ItemId, ...]:
    return tuple(sorted(ids, key=sort_key))


def _id_dict(item_id: ItemId) -> dict[str, Any]:
    kind, key = item_id
    return {"kind": kind.value, "key": key if isinstance(key, str) else list(key)}


def tables_of(item_id: ItemId) -> frozenset[str]:
    """Tablas de las que depende un elemento (para la retirada en cascada)."""
    kind, key = item_id
    if kind is ItemKind.TABLE:
        return frozenset({str(key)})
    if kind is ItemKind.COLUMN:
        return frozenset({str(key).split(".", 1)[0]})
    if kind is ItemKind.VALUE:
        return frozenset({key[0].split(".", 1)[0]})
    return frozenset(col.split(".", 1)[0] for col in key)


def elements_by_id(elements: Elements) -> dict[ItemId, frozenset[Role]]:
    """Identidad de cada elemento de un SQL (R2) → roles (solo columnas)."""
    out: dict[ItemId, frozenset[Role]] = {(ItemKind.TABLE, t): frozenset() for t in elements.tables}
    out |= {(ItemKind.COLUMN, c): roles for c, roles in elements.columns.items()}
    out |= {(ItemKind.VALUE, v): frozenset() for v in elements.values}
    out |= {(ItemKind.JOIN, j): frozenset() for j in elements.joins}
    return out


@dataclass(frozen=True, slots=True)
class StateItem:
    """Elemento del estado: `origin` = turno en que se añadió; `age` = turnos desde su último uso."""

    kind: ItemKind
    key: ItemKey
    origin: int
    age: int
    roles: frozenset[Role] = frozenset()

    @property
    def id(self) -> ItemId:
        return (self.kind, self.key)

    def to_dict(self) -> dict[str, Any]:
        return {
            **_id_dict(self.id),
            "origin": self.origin,
            "age": self.age,
            "roles": sorted(r.value for r in self.roles),
        }


@dataclass(frozen=True, slots=True)
class Trace:
    """Traza de una transición: qué se añadió, conservó, envejeció y retiró (ordenado)."""

    turn: int
    sql: str
    parse_status: ParseStatus
    reset: bool = False
    added: tuple[ItemId, ...] = ()
    kept: tuple[ItemId, ...] = ()
    aged: tuple[ItemId, ...] = ()
    retired: tuple[ItemId, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "turn": self.turn,
            "sql": self.sql,
            "parse_status": self.parse_status.value,
            "reset": self.reset,
            **{name: [_id_dict(i) for i in getattr(self, name)] for name in ("added", "kept", "aged", "retired")},
        }


@dataclass(frozen=True, slots=True)
class SchemaState:
    """Estado inmutable: `version` = turno del último SQL aplicado (0 = vacío); `items` solo con edad ≤ θ."""

    version: int = 0
    items: Mapping[ItemId, StateItem] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", MappingProxyType(dict(self.items)))

    @classmethod
    def empty(cls) -> SchemaState:
        return cls()

    @property
    def active_tables(self) -> frozenset[str]:
        return frozenset(str(key) for kind, key in self.items if kind is ItemKind.TABLE)

    def apply(self, elements: Elements, turn: int, theta: int) -> tuple[SchemaState, Trace]:
        """Estado tras aplicar el SQL del turno `turn` y su traza; el receptor no cambia."""
        if elements.parse_status is not ParseStatus.OK:
            return self, Trace(turn=turn, sql=elements.sql, parse_status=elements.parse_status)
        present = elements_by_id(elements)
        reset = bool(self.active_tables) and not (elements.tables & self.active_tables)
        items: dict[ItemId, StateItem] = {}
        added, kept, aged, retired = [], [], [], []
        for item_id, roles in present.items():
            old = self.items.get(item_id)
            if old is None:
                items[item_id] = StateItem(item_id[0], item_id[1], origin=turn, age=0, roles=roles)
                added.append(item_id)
            else:
                items[item_id] = replace(old, age=0, roles=roles)
                kept.append(item_id)
        for item_id, old in self.items.items():
            if item_id in present:
                continue
            if reset or old.age + 1 > theta:
                retired.append(item_id)
            else:
                items[item_id] = replace(old, age=old.age + 1)
                aged.append(item_id)
        live = {str(key) for kind, key in items if kind is ItemKind.TABLE}
        for item_id in [i for i in items if not tables_of(i) <= live]:  # cascada (invariante de 001)
            del items[item_id]
            retired.append(item_id)
            if item_id in aged:
                aged.remove(item_id)
        trace = Trace(
            turn=turn,
            sql=elements.sql,
            parse_status=elements.parse_status,
            reset=reset,
            added=_sorted(added),
            kept=_sorted(kept),
            aged=_sorted(aged),
            retired=_sorted(retired),
        )
        return SchemaState(version=turn, items=items), trace

    def sorted_items(self) -> tuple[StateItem, ...]:
        return tuple(self.items[i] for i in _sorted(self.items))

    def to_dict(self) -> dict[str, Any]:
        return {"version": self.version, "items": [i.to_dict() for i in self.sorted_items()]}


@dataclass(frozen=True, slots=True)
class StateTimeline:
    """`states[i]` = estado tras SQL_1..SQL_i (`states[0]` vacío); `traces[i−1]` = transición del SQL_i."""

    states: tuple[SchemaState, ...]
    traces: tuple[Trace, ...]

    @property
    def final(self) -> SchemaState:
        return self.states[-1]

    def to_dict(self) -> dict[str, Any]:
        return {"states": [s.to_dict() for s in self.states], "traces": [t.to_dict() for t in self.traces]}


class StateTracker:
    """Reconstruye el estado desde el historial de SQL (predicho en las configuraciones; de referencia en G1)."""

    def __init__(self, extractor: SqlElementExtractor, theta: int) -> None:
        if theta not in THETAS:
            raise ValueError(f"θ = {theta} no está en {sorted(THETAS)}")
        self._extractor = extractor
        self._theta = theta

    @property
    def theta(self) -> int:
        return self._theta

    def replay(self, history: Sequence[str]) -> StateTimeline:
        states = [SchemaState.empty()]
        traces = []
        for turn, sql in enumerate(history, start=1):
            state, trace = states[-1].apply(self._extractor.extract(sql), turn, self._theta)
            states.append(state)
            traces.append(trace)
        return StateTimeline(states=tuple(states), traces=tuple(traces))
