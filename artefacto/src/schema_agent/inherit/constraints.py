"""Enumerate top-level SQL constraints after the state extractor validates the query (006, R2)."""

from __future__ import annotations

import sqlglot
from sqlglot import exp

from schema_agent.inherit.types import ConstraintKind, Enumeration, EnumerationStatus, InheritedConstraint
from schema_agent.models import TurnInput
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.types import ParseStatus


def _conjuncts(node: exp.Expr) -> list[exp.Expr]:
    if isinstance(node, exp.And):
        return [*_conjuncts(node.left), *_conjuncts(node.right)]
    return [node]


def _branches(node: exp.Expr) -> list[exp.Select]:
    if isinstance(node, exp.SetOperation):
        return [*_branches(node.left), *_branches(node.right)]
    if isinstance(node, exp.Subquery):
        return _branches(node.this)
    if isinstance(node, exp.Select):
        return [node]
    raise ValueError(f"unsupported query type: {type(node).__name__}")


def _sql(node: exp.Expr, aliases: dict[str, str]) -> str:
    clean = node.copy()
    for table in clean.find_all(exp.Table):
        table.set("alias", None)
    for column in clean.find_all(exp.Column):
        if column.table.lower() in aliases:
            column.set("table", exp.to_identifier(aliases[column.table.lower()]))
    return clean.sql(dialect="sqlite")


def _items(select: exp.Select) -> list[tuple[ConstraintKind, str]]:
    tables: list[exp.Table] = []
    from_ = select.args.get("from_")
    if isinstance(from_, exp.From) and isinstance(from_.this, exp.Table):
        tables.append(from_.this)
    for join in select.args.get("joins") or []:
        if isinstance(join.this, exp.Table):
            tables.append(join.this)
    aliases = {table.alias_or_name.lower(): table.name for table in tables}
    out: list[tuple[ConstraintKind, str]] = [(ConstraintKind.TABLE, table.name) for table in tables]
    for clause, kind in (("where", ConstraintKind.CONDITION), ("having", ConstraintKind.HAVING)):
        node = select.args.get(clause)
        if node is not None and node.this is not None:
            out.extend((kind, _sql(item, aliases)) for item in _conjuncts(node.this))
    group = select.args.get("group")
    if group is not None:
        out.append((ConstraintKind.GROUP, _sql(group, aliases)))
    order = select.args.get("order")
    limit = select.args.get("limit")
    if order is not None or limit is not None:
        out.append((ConstraintKind.ORDER, " ".join(_sql(node, aliases) for node in (order, limit) if node is not None)))
    if out and select.expressions:
        out.append((ConstraintKind.SELECT, ", ".join(_sql(item, aliases) for item in select.expressions)))
    return out


class ConstraintEnumerator:
    """Deterministic, exception-free enumeration of inherited constraints."""

    def __init__(self, extractor: SqlElementExtractor) -> None:
        self.extractor = extractor

    def enumerate(self, ti: TurnInput) -> Enumeration:
        previous = ti.previous_predicted_sql[-1] if ti.previous_predicted_sql else ""
        if ti.turn == 1:
            return Enumeration(EnumerationStatus.FIRST_TURN, previous)
        if not previous.strip():
            return Enumeration(EnumerationStatus.EMPTY, previous)
        parsed = self.extractor.extract(previous)
        if parsed.parse_status is not ParseStatus.OK:
            return Enumeration(EnumerationStatus.UNPARSEABLE, previous, error=parsed.error)
        try:
            tree = sqlglot.parse_one(previous, read="sqlite")
            if tree is None:
                return Enumeration(EnumerationStatus.UNPARSEABLE, previous, error="empty SQL tree")
            branches = _branches(tree)
            numbered = len(branches) > 1
            constraints: list[InheritedConstraint] = []
            for branch, select in enumerate(branches, 1):
                for index, (kind, value) in enumerate(_items(select), 1):
                    identifier = f"R{branch}.C{index}" if numbered else f"C{index}"
                    constraints.append(InheritedConstraint(identifier, kind, value, branch if numbered else None))
            if not constraints:
                return Enumeration(EnumerationStatus.NO_CONSTRAINTS, previous)
            return Enumeration(EnumerationStatus.OK, previous, tuple(constraints))
        except Exception as exc:  # noqa: BLE001 - enumeration must never raise
            return Enumeration(EnumerationStatus.UNPARSEABLE, previous, error=f"{type(exc).__name__}: {exc}")
