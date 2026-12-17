"""Esquema de una base como objeto de valor `DbSchema` (FR-003b, R8 de 002; data-model.md de 003).

Único módulo de esquema: conserva el DDL `CREATE TABLE` de S1 (`ddl`, mismo texto byte a byte) y añade tablas,
columnas y claves foráneas para el estado (state/) y la restricción del esquema (context/).
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any

from schema_agent.data.sparc import db_path, load_tables

ForeignKey = tuple[str, str, str, str]  # (tabla, columna, tabla referida, columna referida)
FK_HEADER = "-- Claves foráneas de tables.json no declaradas en el DDL:"


@dataclass(frozen=True, slots=True)
class DbSchema:
    """Esquema inmutable de una base; nombres de tablas y columnas en minúsculas.

    `tables` sigue el orden de `sqlite_master`; `statements` guarda el `CREATE TABLE` normalizado de cada tabla;
    `foreign_keys` reúne las declaradas y las de `tables.json`; `missing_fks` son las de `tables.json` que el DDL no
    declara (con sus mayúsculas originales), que el DDL añade como comentario (R8 de 002).
    """

    db_id: str
    tables: tuple[str, ...]
    columns: Mapping[str, tuple[str, ...]]
    foreign_keys: frozenset[ForeignKey]
    statements: Mapping[str, str]
    missing_fks: tuple[ForeignKey, ...] = ()

    def __post_init__(self) -> None:
        known = set(self.tables)
        if len(known) != len(self.tables) or set(self.columns) - known or set(self.statements) - known:
            raise ValueError(f"{self.db_id}: tablas repetidas o desconocidas en columns/statements")
        object.__setattr__(self, "columns", MappingProxyType(dict(self.columns)))
        object.__setattr__(self, "statements", MappingProxyType(dict(self.statements)))

    @property
    def fk_complement(self) -> int:
        """Claves foráneas de `tables.json` añadidas como comentario (como en S1)."""
        return len(self.missing_fks)

    @property
    def names(self) -> frozenset[str]:
        """Nombres de tablas y columnas, para distinguir identificadores de literales entre comillas dobles."""
        return frozenset(self.tables) | {c for cols in self.columns.values() for c in cols}

    @property
    def ddl(self) -> str:
        """DDL completo de S1: todas las tablas en su orden y el complemento de claves foráneas."""
        return self.ddl_for(self.tables)

    def _check(self, tables: Iterable[str]) -> frozenset[str]:
        chosen = frozenset(tables)
        if unknown := chosen - set(self.tables):
            raise ValueError(f"{self.db_id}: tablas desconocidas {sorted(unknown)}")
        return chosen

    def neighbours(self, tables: frozenset[str], depth: int) -> frozenset[str]:
        """Tablas a distancia 1..`depth` de `tables` por claves foráneas (en ambos sentidos), sin incluir `tables`."""
        seen = set(self._check(tables))
        frontier = set(seen)
        for _ in range(depth):
            frontier = {
                other
                for t, _c, rt, _rc in self.foreign_keys
                for here, other in ((t, rt), (rt, t))
                if here in frontier and other not in seen
            }
            seen |= frontier
        return frozenset(seen - tables)

    def ddl_for(self, tables: Iterable[str], first: Iterable[str] = (), mark: str | None = None) -> str:
        """`CREATE TABLE` de `tables` en el orden del esquema, con las de `first` delante (y `mark` antes de cada una).

        Añade el comentario de las claves foráneas no declaradas cuyas dos tablas están elegidas.
        """
        chosen = self._check(tables)
        front = self._check(first)
        if front - chosen:
            raise ValueError(f"{self.db_id}: {sorted(front - chosen)} en first pero no en tables")
        ordered = [t for t in self.tables if t in front] + [t for t in self.tables if t in chosen - front]
        parts: list[str] = []
        for t in ordered:
            if mark is not None and t in front:
                parts.append(mark)
            parts.append(self.statements[t])
        missing = [fk for fk in self.missing_fks if fk[0].lower() in chosen and fk[2].lower() in chosen]
        if missing:
            parts.append(FK_HEADER)
            parts.extend(f"-- FOREIGN KEY {ta}.{ca} REFERENCES {tb}.{cb}" for ta, ca, tb, cb in missing)
        return "\n".join(parts)


def _normalize(sql: str) -> str:
    sql = re.sub(r"\s+", " ", sql.strip())
    sql = re.sub(r"\(\s+", "(", sql)
    sql = re.sub(r"\s+\)", ")", sql)
    sql = re.sub(r"\s*,\s*", ", ", sql)
    return sql + ";"


def _columns(conn: sqlite3.Connection, table: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Columnas en minúsculas y columnas de la clave primaria."""
    rows = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    cols = tuple(r[1].lower() for r in rows)
    pk = tuple(r[1].lower() for r in sorted(rows, key=lambda r: r[5]) if r[5])
    return cols, pk


def _declared_fks(conn: sqlite3.Connection, table: str) -> set[ForeignKey]:
    rows = conn.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
    # id, seq, table(ref), from, to, ...
    return {(table.lower(), r[3].lower(), r[2].lower(), (r[4] or "").lower()) for r in rows}


def _tables_json_fks(entry: dict[str, Any]) -> list[ForeignKey]:
    tnames = entry["table_names_original"]
    cols = entry["column_names_original"]
    out = []
    for a, b in entry["foreign_keys"]:
        ta, ca = cols[a]
        tb, cb = cols[b]
        out.append((tnames[ta], ca, tnames[tb], cb))
    return out


def _resolve(
    fks: Iterable[ForeignKey], columns: Mapping[str, tuple[str, ...]], pks: Mapping[str, tuple[str, ...]]
) -> frozenset[ForeignKey]:
    """Claves foráneas válidas: tablas y columnas existentes; columna referida vacía → clave primaria única."""
    out = set()
    for t, c, rt, ref in fks:
        rc = pks[rt][0] if not ref and len(pks.get(rt, ())) == 1 else ref
        if t in columns and rt in columns and c in columns[t] and rc in columns[rt]:
            out.add((t, c, rt, rc))
    return frozenset(out)


def build_schema(db_id: str, root: Path | str | None = None) -> DbSchema:
    path = db_path(db_id, root)
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL "
            "AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
        ).fetchall()
        declared: set[ForeignKey] = set()
        columns: dict[str, tuple[str, ...]] = {}
        pks: dict[str, tuple[str, ...]] = {}
        for name, _ in rows:
            declared |= _declared_fks(conn, name)
            columns[name.lower()], pks[name.lower()] = _columns(conn, name)
    finally:
        conn.close()
    missing: list[ForeignKey] = []
    from_json: list[ForeignKey] = []
    entry = load_tables(root).get(db_id)
    if entry:
        loose = {(d[0], d[1], d[2]) for d in declared}
        for ta, ca, tb, cb in _tables_json_fks(entry):
            key = (ta.lower(), ca.lower(), tb.lower(), cb.lower())
            from_json.append(key)
            if key not in declared and key[:3] not in loose:
                missing.append((ta, ca, tb, cb))
    return DbSchema(
        db_id=db_id,
        tables=tuple(name.lower() for name, _ in rows),
        columns=columns,
        foreign_keys=_resolve([*declared, *from_json], columns, pks),
        statements={name.lower(): _normalize(sql) for name, sql in rows},
        missing_fks=tuple(missing),
    )


@lru_cache(maxsize=256)
def _cached(db_id: str, root: str | None) -> DbSchema:
    return build_schema(db_id, root)


def get_schema(db_id: str, root: Path | str | None = None) -> DbSchema:
    """Esquema en caché por base; el mismo DDL para todas las configuraciones."""
    return _cached(db_id, str(root) if root else None)


def fk_complement_count(db_ids: list[str], root: Path | str | None = None) -> int:
    """Cuántas de estas bases necesitaron el complemento de claves foráneas (R8)."""
    return sum(1 for d in db_ids if get_schema(d, root).fk_complement > 0)
