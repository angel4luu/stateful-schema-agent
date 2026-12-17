"""Read-only lookup of SQL string literals in their database columns (007, R4)."""

from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path
from typing import Literal

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel

from schema_agent.data.schema import DbSchema
from schema_agent.fewshot.types import ValueFix
from schema_agent.harness.sql_exec import TIMEOUT_S

_DOUBLE_QUOTED = re.compile(r'"([^"]*)"')
_DATE = re.compile(r"\d{4}-\d{1,2}-\d{1,2}")


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class ValueFixer:
    def __init__(self, db_file: Path, schema: DbSchema, timeout_s: float = TIMEOUT_S) -> None:
        self.db_file = Path(db_file)
        self.schema = schema
        self.timeout_s = timeout_s

    def _table(self, column: exp.Column) -> str | None:
        scope = column.find_ancestor(exp.Select)
        if scope is None:
            return None
        aliases: dict[str, str] = {}
        for table_node in scope.find_all(exp.Table):
            if table_node.find_ancestor(exp.Select) is scope:
                aliases[table_node.alias_or_name.lower()] = table_node.name.lower()
                aliases[table_node.name.lower()] = table_node.name.lower()
        name = column.name.lower()
        if column.table:
            table = aliases.get(column.table.lower())
            if table is None or table not in self.schema.columns:
                return None
            return table if name in self.schema.columns[table] else None
        matches = [t for t in set(aliases.values()) if t in self.schema.columns and name in self.schema.columns[t]]
        return matches[0] if len(matches) == 1 else None

    def _lookup(
        self, conn: sqlite3.Connection, table: str, column: str, literal: str
    ) -> tuple[str | None, Literal["exact", "replaced", "ambiguous", "no_match"]]:
        exact = conn.execute(f"SELECT 1 FROM {_quote(table)} WHERE {_quote(column)} = ? LIMIT 1", (literal,)).fetchone()
        if exact:
            return None, "exact"
        query = (
            f"SELECT DISTINCT {_quote(column)} FROM {_quote(table)} "
            f"WHERE lower(trim({_quote(column)})) = lower(trim(?)) LIMIT 3"
        )
        matches = [row[0] for row in conn.execute(query, (literal,)).fetchall() if isinstance(row[0], str)]
        if len(matches) == 1:
            return matches[0], "replaced"
        return None, "ambiguous" if matches else "no_match"

    def fix(self, sql: str) -> tuple[str, list[ValueFix]]:
        cleaned = _DOUBLE_QUOTED.sub(lambda m: "'" + m.group(1).replace("'", "''") + "'", sql)
        try:
            tree = sqlglot.parse_one(cleaned, read="sqlite", error_level=ErrorLevel.RAISE)
            if tree is None:
                raise ValueError("empty SQL")
        except (sqlglot.errors.SqlglotError, ValueError):
            return sql, [ValueFix("generation", "", "", None, "unparseable")]

        targets: list[tuple[exp.Column, exp.Literal]] = []
        for node in tree.walk():
            if isinstance(node, (exp.EQ, exp.NEQ)):
                for left, right in ((node.left, node.right), (node.right, node.left)):
                    if isinstance(left, exp.Column) and isinstance(right, exp.Literal) and right.is_string:
                        targets.append((left, right))
            elif isinstance(node, exp.In) and isinstance(node.this, exp.Column):
                targets.extend(
                    (node.this, lit) for lit in node.expressions if isinstance(lit, exp.Literal) and lit.is_string
                )

        fixes: list[ValueFix] = []
        replaced = False
        try:
            conn = sqlite3.connect(f"file:{self.db_file}?mode=ro", uri=True)
            deadline = time.monotonic() + self.timeout_s
            conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
            try:
                for col, literal_node in targets:
                    literal = str(literal_node.this)
                    if _DATE.fullmatch(literal):
                        continue
                    table = self._table(col)
                    full_column = f"{table}.{col.name}" if table else col.sql()
                    if table is None:
                        fixes.append(ValueFix("generation", full_column, literal, None, "no_table"))
                        continue
                    value, status = self._lookup(conn, table, col.name, literal)
                    fixes.append(ValueFix("generation", full_column, literal, value, status))
                    if value is not None:
                        literal_node.replace(exp.Literal.string(value))
                        replaced = True
            finally:
                conn.close()
        except (sqlite3.Error, OSError, ValueError, TypeError):
            return sql, [ValueFix("generation", "", "", None, "unparseable")]
        return (tree.sql(dialect="sqlite") if replaced else sql), fixes
