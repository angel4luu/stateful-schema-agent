"""Valores cerrados del estado y de la restricción del esquema (data-model.md; R14: sin cadenas mágicas)."""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    """Rol de una columna en un SQL (R2)."""

    SELECT = "select"
    FILTER = "filter"
    GROUP = "group"
    ORDER = "order"


class ItemKind(StrEnum):
    """Tipo de elemento del estado."""

    TABLE = "table"
    COLUMN = "column"
    VALUE = "value"
    JOIN = "join"


class ParseStatus(StrEnum):
    """Resultado del análisis de un SQL: `empty` si no hay SQL; `unparseable` si falla el análisis o la calificación."""

    OK = "ok"
    UNPARSEABLE = "unparseable"
    EMPTY = "empty"


class TableOrigin(StrEnum):
    """Por qué una tabla entra en el subesquema restringido; precedencia en este orden (R5)."""

    STATE = "state"
    NEIGHBOUR = "neighbour"
    CANDIDATE = "candidate"
    FALLBACK = "fallback"


class Fallback(StrEnum):
    """Respaldo de la restricción cuando el conjunto de tablas queda vacío (R5)."""

    FULL_SCHEMA = "full_schema"
    CANDIDATE_NEIGHBOURS = "candidate_neighbours"
