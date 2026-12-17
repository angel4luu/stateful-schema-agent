"""Esquemas pequeños construidos a mano para las pruebas de state/ y context/ (sin depender de SParC)."""

from __future__ import annotations

from collections.abc import Iterable

from schema_agent.data.schema import DbSchema, ForeignKey

CONCERT_COLUMNS: dict[str, list[str]] = {
    "stadium": ["stadium_id", "name", "capacity"],
    "singer": ["singer_id", "name", "country", "age"],
    "concert": ["concert_id", "concert_name", "year", "stadium_id"],
    "singer_in_concert": ["concert_id", "singer_id"],
    "museum": ["museum_id", "name"],
}
CONCERT_FKS: tuple[ForeignKey, ...] = (
    ("concert", "stadium_id", "stadium", "stadium_id"),
    ("singer_in_concert", "concert_id", "concert", "concert_id"),
    ("singer_in_concert", "singer_id", "singer", "singer_id"),
)


def make_schema(
    db_id: str = "concert_toy",
    columns: dict[str, list[str]] | None = None,
    fks: Iterable[ForeignKey] = CONCERT_FKS,
) -> DbSchema:
    cols = columns if columns is not None else CONCERT_COLUMNS
    return DbSchema(
        db_id=db_id,
        tables=tuple(cols),
        columns={t: tuple(cs) for t, cs in cols.items()},
        foreign_keys=frozenset(fks),
        statements={t: f"CREATE TABLE {t} ({', '.join(cs)});" for t, cs in cols.items()},
    )
