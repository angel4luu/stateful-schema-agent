"""R10 heritage measures copied from resultados/exploracion/r21/sobreherencia.py
(`tables`, `conditions`, `inherited`) and resultados/exploracion/diseno/diseno.py
(`herencia_omitida`, using `r22_conditions` from resultados/exploracion/fallos/fallos.py).
The original regular-expression rules are kept unchanged.
"""

from __future__ import annotations

import re

from schema_agent.models import TurnRecord


def tables(sql: str) -> set[str]:
    return {t.lower() for t in re.findall(r"(?:from|join)\s+([A-Za-z_]\w*)", sql, re.I)}


def conditions(sql: str) -> set[str]:
    m = re.search(r"\bwhere\b(.*?)(group by|order by|limit|$)", sql, re.I | re.S)
    if not m:
        return set()
    parts = re.split(r"\band\b|\bor\b", m.group(1), flags=re.I)
    return {re.sub(r"[\s\"']", "", re.sub(r"\bt\d\.", "", c.lower())) for c in parts if c.strip()}


def r22_conditions(sql: str) -> set[str]:
    m = re.search(r"\bwhere\b(.*?)(group by|order by|limit|$)", sql, re.I | re.S)
    if not m:
        return set()
    parts = re.split(r"\band\b|\bor\b", m.group(1), flags=re.I)
    return {re.sub(r"[\s\"']", "", re.sub(r"\bt\d\.", "", c.lower())) for c in parts if c.strip()}


def overinherited(record: TurnRecord) -> bool:
    """R22's ``inherited`` on erroneous turns at position two or later."""
    if record.turn < 2 or record.ex != 0:
        return False
    prev = record.input.get("previous_predicted_sql") or []
    if not prev:
        return False
    p, s, g = prev[-1], record.output.sql, record.gold_sql
    return bool(((tables(s) - tables(g)) & tables(p)) or ((conditions(s) - conditions(g)) & conditions(p)))


def underinherited(record: TurnRecord, previous: TurnRecord | None) -> bool:
    """The ``herencia_omitida`` lines from the design analysis on erroneous later turns."""
    if record.turn < 2 or record.ex != 0 or previous is None:
        return False
    keep = r22_conditions(record.gold_sql) & r22_conditions(previous.gold_sql)
    return bool(keep - r22_conditions(record.output.sql or ""))
