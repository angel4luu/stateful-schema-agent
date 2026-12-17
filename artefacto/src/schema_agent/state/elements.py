"""Elementos de un SQL (tablas, columnas con rol, valores de filtro y uniones) con `sqlglot` (R1–R2).

El extractor no lanza excepciones: un SQL vacío da `ParseStatus.EMPTY` y uno que no se analiza o no se califica contra
el esquema de la base, `ParseStatus.UNPARSEABLE` con el mensaje del analizador.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from types import MappingProxyType
from typing import Any

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import Scope, traverse_scope

from schema_agent.data.schema import DbSchema
from schema_agent.state.types import ParseStatus, Role

Value = tuple[str, str, str]  # (tabla.columna, operador, literal normalizado)
Join = tuple[str, str]  # par canónico (tabla.columna, tabla.columna), ordenado

# Literal entre comillas simples (se respeta) o texto entre comillas dobles (grupo 1).
_ANSI = re.compile(r"\x1b\[[0-9;]*m")  # sqlglot subraya el error con secuencias de terminal
_QUOTED = re.compile(r"'(?:[^']|'')*'|\"([^\"]*)\"")

_CLAUSE_ROLE = {
    "expressions": Role.SELECT,
    "where": Role.FILTER,
    "having": Role.FILTER,
    "group": Role.GROUP,
    "order": Role.ORDER,
}
_ON = "on"

_BINARY_OPS: dict[type[exp.Expr], str] = {
    exp.EQ: "=",
    exp.NEQ: "!=",
    exp.LT: "<",
    exp.GT: ">",
    exp.LTE: "<=",
    exp.GTE: ">=",
    exp.Like: "like",
}
_FLIPPED = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}


def _table_of(key: str) -> str:
    return key.split(".", 1)[0]


@dataclass(frozen=True, slots=True)
class Elements:
    """Elementos de un SQL; nombres reales en minúsculas. Invariante: todo pertenece a una tabla de `tables`."""

    sql: str
    parse_status: ParseStatus
    tables: frozenset[str] = frozenset()
    columns: Mapping[str, frozenset[Role]] = field(default_factory=dict)
    values: frozenset[Value] = frozenset()
    joins: frozenset[Join] = frozenset()
    error: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "columns", MappingProxyType(dict(self.columns)))
        referenced = (
            {_table_of(c) for c in self.columns}
            | {_table_of(v[0]) for v in self.values}
            | {_table_of(c) for j in self.joins for c in j}
        )
        if not referenced <= self.tables:
            raise ValueError(f"elementos de tablas ausentes: {sorted(referenced - self.tables)}")
        if self.parse_status is not ParseStatus.OK and self.tables:
            raise ValueError(f"un SQL con estado {self.parse_status} no tiene elementos")

    def to_dict(self) -> dict[str, Any]:
        return {
            "sql": self.sql,
            "parse_status": self.parse_status.value,
            "tables": sorted(self.tables),
            "columns": {k: sorted(r.value for r in v) for k, v in sorted(self.columns.items())},
            "values": [list(v) for v in sorted(self.values)],
            "joins": [list(j) for j in sorted(self.joins)],
            "error": self.error,
        }


def _canonical_number(text: str) -> str:
    try:
        d = Decimal(text)
    except InvalidOperation:
        return text
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.normalize(), "f")


def _literal(node: exp.Expr) -> str | None:
    """Texto normalizado de un literal (cadena sin comillas; número canónico); None si no es un literal."""
    if isinstance(node, exp.Neg) and isinstance(node.this, exp.Literal) and not node.this.is_string:
        return _canonical_number("-" + node.this.this)
    if isinstance(node, exp.Literal):
        return str(node.this) if node.is_string else _canonical_number(node.this)
    return None


class _ScopeReader:
    """Lee un ámbito (`SELECT`) calificado: alias → tabla real, rol de cada columna, valores y uniones."""

    def __init__(self, scope: Scope) -> None:
        self.select = scope.expression
        self.alias = {name: src.name for name, src in scope.sources.items() if isinstance(src, exp.Table)}
        # Todas las columnas del ámbito; `scope.columns` omite las de ORDER BY que repiten una de la lista SELECT.
        self.columns = [c for c in self.select.find_all(exp.Column) if c.find_ancestor(exp.Select) is self.select]

    def key(self, node: exp.Expr) -> str | None:
        if isinstance(node, exp.Column) and node.table in self.alias:
            return f"{self.alias[node.table]}.{node.name}"
        return None

    def clause(self, node: exp.Expr) -> str | None:
        """Cláusula del `SELECT` del ámbito que contiene `node`: `expressions`, `where`, …, o `on`."""
        child = node
        while child.parent is not None and child.parent is not self.select:
            if isinstance(child.parent, exp.Join) and child.arg_key == _ON:
                return _ON
            child = child.parent
        return child.arg_key if child.parent is self.select else None

    def role(self, node: exp.Expr) -> Role | None:
        return _CLAUSE_ROLE.get(self.clause(node) or "")

    def _projection_columns(self) -> dict[str, list[exp.Column]]:
        """Alias de la lista SELECT → columnas de su expresión (`ORDER BY age` remite a `singer.age AS age`)."""
        out: dict[str, list[exp.Column]] = {}
        for proj in self.select.args.get("expressions") or []:
            if isinstance(proj, exp.Alias):
                out[proj.alias] = list(proj.find_all(exp.Column))
        return out

    def column_roles(self) -> list[tuple[str, Role]]:
        projections = self._projection_columns()
        out = []
        for col in self.columns:
            role = self.role(col)
            if role is None:
                continue
            key = self.key(col)
            if key is not None:
                out.append((key, role))
            elif not col.table and col.name in projections:
                out.extend((k, role) for c in projections[col.name] if (k := self.key(c)) is not None)
        return out

    def _own(self, node: exp.Expr) -> bool:
        """El predicado pertenece a este ámbito (no a una subconsulta) y a un filtro (`WHERE`/`HAVING`)."""
        return node.find_ancestor(exp.Select) is self.select and self.role(node) is Role.FILTER

    def values(self) -> set[Value]:
        out: set[Value] = set()
        for clause in ("where", "having"):
            root = self.select.args.get(clause)
            if root is None:
                continue
            for node in root.find_all(exp.Predicate):
                if self._own(node):
                    out |= self._predicate_values(node)
        return out

    @staticmethod
    def _negated(node: exp.Expr) -> bool:
        """Paridad de los `NOT` entre el predicado y su cláusula (`WHERE`/`HAVING`), con paréntesis y `AND`/`OR`
        intermedios: `NOT (a = 1 AND …)` marca `a = 1` como negado; `NOT NOT a = 1`, no."""
        negations = 0
        parent = node.parent
        while parent is not None and not isinstance(parent, (exp.Where, exp.Having, exp.Select)):
            negations += isinstance(parent, exp.Not)
            parent = parent.parent
        return negations % 2 == 1

    def _predicate_values(self, node: exp.Expr) -> set[Value]:
        negated = self._negated(node)
        prefix = "not " if negated else ""
        if type(node) in _BINARY_OPS and isinstance(node, exp.Binary):
            op = _BINARY_OPS[type(node)]
            for col, lit, flip in ((node.left, node.right, False), (node.right, node.left, True)):
                key, text = self.key(col), _literal(lit)
                if key is not None and text is not None:
                    return {(key, prefix + (_FLIPPED.get(op, op) if flip else op), text)}
            return set()
        if isinstance(node, exp.In):
            key = self.key(node.this)
            texts = [_literal(e) for e in node.expressions]
            return {(key, prefix + "in", t) for t in texts if t is not None} if key else set()
        if isinstance(node, exp.Between):
            key = self.key(node.this)
            texts = [_literal(node.args["low"]), _literal(node.args["high"])]
            return {(key, prefix + "between", t) for t in texts if t is not None} if key else set()
        return set()

    def joins(self) -> set[Join]:
        out: set[Join] = set()
        for join in self.select.args.get("joins") or []:
            on = join.args.get(_ON)
            if on is None:
                continue
            for eq in on.find_all(exp.EQ):
                a, b = self.key(eq.left), self.key(eq.right)
                if a is not None and b is not None and eq.find_ancestor(exp.Select) is self.select:
                    first, second = sorted((a, b))
                    out.add((first, second))
        return out


class SqlElementExtractor:
    """Extrae los elementos de un SQL contra el esquema de una base (R1–R2). Determinista y sin excepciones."""

    def __init__(self, schema: DbSchema) -> None:
        self._schema = schema
        self._names = schema.names
        self._mapping: dict[str, object] = {t: dict.fromkeys(cols, "TEXT") for t, cols in schema.columns.items()}

    def _normalize_quotes(self, sql: str) -> str:
        """Comillas dobles → literal entre comillas simples, salvo que el texto sea un nombre de la base (R1)."""

        def replace(m: re.Match[str]) -> str:
            inner = m.group(1)
            if inner is None or inner.lower() in self._names:
                return m.group(0)
            return "'" + inner.replace("'", "''") + "'"

        return _QUOTED.sub(replace, sql)

    def _qualified(self, sql: str) -> exp.Expr:
        statements = [s for s in sqlglot.parse(self._normalize_quotes(sql), read="sqlite") if s is not None]
        if len(statements) != 1:
            raise ValueError(f"se esperaba una sentencia y hay {len(statements)}")
        tree = statements[0]
        if not isinstance(tree, exp.Query):
            raise ValueError(f"no es una consulta: {type(tree).__name__}")
        for ident in tree.find_all(exp.Identifier):
            ident.set("this", ident.this.lower())
            ident.set("quoted", False)
        return qualify(
            tree,
            schema=self._mapping,
            dialect="sqlite",
            validate_qualify_columns=True,
            quote_identifiers=False,
            expand_stars=False,
        )

    def extract(self, sql: str) -> Elements:
        if not sql.strip():
            return Elements(sql=sql, parse_status=ParseStatus.EMPTY)
        try:
            return self._elements(sql)
        except Exception as e:  # noqa: BLE001 — el extractor nunca lanza (contracts/estado.md)
            return Elements(
                sql=sql, parse_status=ParseStatus.UNPARSEABLE, error=_ANSI.sub("", f"{type(e).__name__}: {e}")
            )

    def _elements(self, sql: str) -> Elements:
        tables: set[str] = set()
        columns: dict[str, set[Role]] = {}
        values: set[Value] = set()
        joins: set[Join] = set()
        for scope in map(_ScopeReader, traverse_scope(self._qualified(sql))):
            tables |= set(scope.alias.values())
            for key, role in scope.column_roles():
                columns.setdefault(key, set()).add(role)
            values |= scope.values()
            joins |= scope.joins()
        # `qualify` no rechaza tablas ausentes del esquema (p. ej., SQL de otra base): se exige aquí (R1).
        unknown = sorted(tables - self._schema.columns.keys())
        if unknown:
            raise ValueError(f"tablas que no están en {self._schema.db_id}: {unknown}")
        return Elements(
            sql=sql,
            parse_status=ParseStatus.OK,
            tables=frozenset(tables),
            columns={k: frozenset(v) for k, v in columns.items()},
            values=frozenset(values),
            joins=frozenset(joins),
        )
