# ruff: noqa: BLE001, E741  # copied analysis rules
"""R8 rules copied from resultados/exploracion/fallos/fallos.py (`clasificar`, dependencies)
and resultados/exploracion/diseno/diseno.py (`enmascarar`, `cotas` value lines).
Only field access is adapted from JSON dicts to TurnRecord.
"""

from __future__ import annotations

import re
from typing import TypedDict, cast

import sqlglot
from sqlglot import exp

from schema_agent.models import TurnRecord

ORDEN = [
    "error",
    "distraccion",
    "herencia",
    "tabla_faltante",
    "tabla_extra",
    "seleccion",
    "condicion",
    "agrupacion_orden",
    "otros",
]


def r22_tables(sql: str) -> set[str]:
    return {t.lower() for t in re.findall(r"(?:from|join)\s+([A-Za-z_]\w*)", sql, re.I)}


def r22_conditions(sql: str) -> set[str]:
    m = re.search(r"\bwhere\b(.*?)(group by|order by|limit|$)", sql, re.I | re.S)
    if not m:
        return set()
    parts = re.split(r"\band\b|\bor\b", m.group(1), flags=re.I)
    return {re.sub(r"[\s\"']", "", re.sub(r"\bt\d\.", "", c.lower())) for c in parts if c.strip()}


def inherited(r: TurnRecord) -> bool:
    prev = r.input.get("previous_predicted_sql")
    if not prev:
        return False
    p, s, g = prev[-1], r.output.sql, r.gold_sql
    return bool(
        ((r22_tables(s) - r22_tables(g)) & r22_tables(p))
        or ((r22_conditions(s) - r22_conditions(g)) & r22_conditions(p))
    )


class Components(TypedDict):
    tablas: set[str]
    select: list[str]
    where: set[str]
    resto: tuple[str, ...]


def componentes(sql: str) -> Components | None:
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return None
    if not isinstance(tree, exp.Select):
        return None
    for c in tree.find_all(exp.Column):
        c.set("table", None)
    sel = sorted(
        cast(exp.Expression, e.this if isinstance(e, exp.Alias) else e).sql().lower() for e in tree.expressions
    )
    where = tree.args.get("where")
    conds = set()
    if where is not None:
        conds = (
            {c.sql().lower() for c in cast(exp.Expression, where.this).flatten()}
            if isinstance(where.this, exp.And)
            else {cast(exp.Expression, where.this).sql().lower()}
        )
    resto = tuple(
        (cast(exp.Expression, tree.args.get(k)).sql().lower() if tree.args.get(k) is not None else "")
        for k in ("group", "having", "order", "limit")
    )
    return {"tablas": {t.name.lower() for t in tree.find_all(exp.Table)}, "select": sel, "where": conds, "resto": resto}


def clasificar(r: TurnRecord, con_subesquema: bool) -> tuple[str, set[str], bool | None]:
    sql = (r.output.sql or "").strip()
    if not sql or not r.execution.ok:
        return "error", {"error"}, None
    p, g = componentes(sql), componentes(r.gold_sql)
    tp, tg = r22_tables(sql), r22_tables(r.gold_sql)
    if p is not None and g is not None:
        tp, tg = p["tablas"], g["tablas"]
    multi = set()
    if any("__" in t for t in tp - tg):
        multi.add("distraccion")
    if r.turn >= 2 and inherited(r):
        multi.add("herencia")
    faltan = tg - tp
    if faltan:
        multi.add("tabla_faltante")
    if {t for t in tp - tg if "__" not in t}:
        multi.add("tabla_extra")
    if p is not None and g is not None and tp == tg:
        if p["select"] != g["select"]:
            multi.add("seleccion")
        if p["where"] != g["where"]:
            multi.add("condicion")
        if p["resto"] != g["resto"]:
            multi.add("agrupacion_orden")
    principal = next((c for c in ORDEN if c in multi), "otros")
    fuera = None
    if con_subesquema and principal == "tabla_faltante":
        det = r.output.details
        sub = det.get("restricted") or {}
        escalado = "escalated" in (det.get("agentic") or {})
        if not sub.get("full_schema") and not escalado:
            fuera = bool({t for t in faltan} - {t.lower() for t in (sub.get("tables") or {})})
    return principal, multi or {"otros"}, fuera


def selection_error(record: TurnRecord, con_subesquema: bool) -> bool:
    return record.turn >= 2 and record.ex == 0 and clasificar(record, con_subesquema)[0] == "seleccion"


def enmascarar(sql: str) -> tuple[str, list[str]] | None:
    """Copy of diseno.py's mask, including double-quoted Spider literals."""
    sql = re.sub(r'"([^"]*)"', lambda m: "'" + m.group(1).replace("'", "''") + "'", sql)
    try:
        t = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return None
    for c in t.find_all(exp.Column):
        c.set("table", None)
    for a in list(t.find_all(exp.TableAlias)):
        a.pop()
    lits = sorted(l.this for l in t.find_all(exp.Literal))
    for lit in list(t.find_all(exp.Literal)):
        lit.replace(exp.Literal.string("?"))
    return t.sql().lower(), lits


def value_error(record: TurnRecord) -> bool:
    if record.turn < 2 or record.ex == 1 or not record.execution.ok:
        return False
    p, g = enmascarar(record.output.sql), enmascarar(record.gold_sql)
    return bool(p and g and p[0] == g[0] and p[1] != g[1])
