"""Qué esquema ve el modelo (R4, R5; FR-003, FR-004): una vista por estrategia detrás de `SchemaView`.

| Vista | Configuraciones | DDL |
|---|---|---|
| `FullSchemaView` | A0 | DDL completo de S1 |
| `ActiveFirstSchemaView` | B1-min, B2-min | DDL completo con las tablas activas primero y marcadas |
| `RestrictedSchemaView` | C-min | tablas del estado + vecinas + candidatas, activas primero y marcadas |
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Protocol

from schema_agent.context.candidates import CandidateSource
from schema_agent.data.schema import DbSchema
from schema_agent.state.params import NEIGHBOUR_DEPTHS
from schema_agent.state.types import Fallback, TableOrigin

ACTIVE_MARK = "-- active in this conversation"


@dataclass(frozen=True, slots=True)
class RestrictedSchema:
    """Tablas del subesquema con su origen; `full_schema` = sin restricción (estado vacío o respaldo)."""

    tables: Mapping[str, TableOrigin]
    full_schema: bool
    depth: int
    k: int
    fallback: Fallback

    def __post_init__(self) -> None:
        object.__setattr__(self, "tables", MappingProxyType(dict(self.tables)))

    def contains(self, tables: frozenset[str]) -> bool:
        return self.full_schema or tables <= self.tables.keys()

    def to_dict(self) -> dict[str, Any]:
        return {
            "tables": {t: o.value for t, o in sorted(self.tables.items())},
            "full_schema": self.full_schema,
            "params": {"depth": self.depth, "k": self.k, "fallback": self.fallback.value},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RestrictedSchema:
        """Inversa de `to_dict` (subesquema registrado en `details` de C-min)."""
        params = data["params"]
        return cls(
            tables={t: TableOrigin(o) for t, o in data["tables"].items()},
            full_schema=bool(data["full_schema"]),
            depth=int(params["depth"]),
            k=int(params["k"]),
            fallback=Fallback(params["fallback"]),
        )


@dataclass(frozen=True, slots=True)
class SchemaContext:
    """DDL que recibe el modelo y, en C-min, el subesquema restringido que lo produjo."""

    ddl: str
    restricted: RestrictedSchema | None = None


class SchemaView(Protocol):
    def build(self, schema: DbSchema, active_tables: frozenset[str], question: str) -> SchemaContext: ...


class FullSchemaView:
    """A0: el DDL completo de S1, sin marcas."""

    def build(self, schema: DbSchema, active_tables: frozenset[str], question: str) -> SchemaContext:
        return SchemaContext(ddl=schema.ddl)


class ActiveFirstSchemaView:
    """B1-min y B2-min: todas las tablas, con las activas primero y marcadas (R4)."""

    def build(self, schema: DbSchema, active_tables: frozenset[str], question: str) -> SchemaContext:
        return SchemaContext(ddl=schema.ddl_for(schema.tables, first=active_tables, mark=ACTIVE_MARK))


class RestrictedSchemaView:
    """C-min: estado ∪ vecinas a distancia ≤ d ∪ K candidatas; esquema completo con el estado vacío (R5).

    Con estado, el subesquema nunca queda vacío (contiene las tablas activas), así que `Fallback.FULL_SCHEMA` no añade
    nada: el esquema completo solo aparece con el estado vacío. `Fallback.CANDIDATE_NEIGHBOURS` añade siempre las
    vecinas de las candidatas (origen `fallback`), no solo cuando el conjunto queda vacío.
    """

    def __init__(self, candidates: CandidateSource, depth: int, k: int, fallback: Fallback) -> None:
        if depth not in NEIGHBOUR_DEPTHS:
            raise ValueError(f"depth = {depth} no está en {sorted(NEIGHBOUR_DEPTHS)}")
        if k < 1:
            raise ValueError(f"k = {k} debe ser ≥ 1")
        self._candidates = candidates
        self._depth = depth
        self._k = k
        self._fallback = fallback

    def _restricted(self, tables: Mapping[str, TableOrigin], full: bool) -> RestrictedSchema:
        return RestrictedSchema(tables=tables, full_schema=full, depth=self._depth, k=self._k, fallback=self._fallback)

    def build(self, schema: DbSchema, active_tables: frozenset[str], question: str) -> SchemaContext:
        if not active_tables:
            return SchemaContext(ddl=schema.ddl, restricted=self._restricted({}, full=True))
        origins: dict[str, TableOrigin] = dict.fromkeys(sorted(active_tables), TableOrigin.STATE)
        for t in sorted(schema.neighbours(active_tables, self._depth)):
            origins.setdefault(t, TableOrigin.NEIGHBOUR)
        candidates = [t for t, _score in self._candidates.candidates(question, schema, self._k)]
        for t in candidates:
            origins.setdefault(t, TableOrigin.CANDIDATE)
        if self._fallback is Fallback.CANDIDATE_NEIGHBOURS:
            for t in sorted(schema.neighbours(frozenset(candidates), self._depth)):
                origins.setdefault(t, TableOrigin.FALLBACK)
        ddl = schema.ddl_for(origins, first=active_tables, mark=ACTIVE_MARK)
        return SchemaContext(ddl=ddl, restricted=self._restricted(origins, full=False))
