"""Offline replay of the stored agentic trace of a turn (Claude Code's version; no model calls).

`replay` follows the SQL of each stored step (restricted first attempt when the turn escalated, first attempt, final)
and returns the SQL the flow would have answered with under two switches:
- `value_search`: the value fixer acts on each SQL before it is executed (as the configuration does);
- `empty_fallback`: a restricted first attempt that runs with zero rows escalates to the full schema (as Ag+E2 does).
With both at their stored setting (False, True) the replay returns the stored final SQL.
"""

from __future__ import annotations

from collections.abc import Callable

from schema_agent.models import Execution, TurnRecord


def replay(
    rec: TurnRecord,
    fix: Callable[[str], str],
    run_sql: Callable[[str], Execution],
    value_search: bool,
    empty_fallback: bool,
    *,
    fallback_rule: str = "stored",
    has_unmatched: Callable[[str], bool] | None = None,
) -> tuple[str, str, int]:
    """Return (sql, path label, model calls kept from the stored turn).

    `fallback_rule` refines what happens when the restricted first attempt runs with zero rows:
    - "stored": escalate to the full schema (subject to `empty_fallback`);
    - "keep_first_if_full_fails": escalate, but answer with the first attempt if the full-schema SQL is empty or fails;
    - "only_if_unmatched": escalate only when `has_unmatched(first attempt)` is true.
    """
    ag = rec.output.details.get("agentic") or {}
    final = rec.output.sql or ""
    calls = len(rec.output.llm_calls)
    step = (lambda s: fix(s) if s.strip() else s) if value_search else (lambda s: s)

    esc = ag.get("escalated") or {}
    if esc.get("first"):
        s0 = esc["first"].get("sql") or ""
        n0 = step(s0)
        if n0 != s0:
            exe = run_sql(n0)
            if exe.ok and exe.rows:
                return n0, "evita_escalado", 1
        if esc.get("trigger") == "empty":
            if not empty_fallback:
                return n0, "sin_respaldo_por_vacio", 1
            if fallback_rule == "only_if_unmatched" and has_unmatched is not None and not has_unmatched(s0):
                return n0, "sin_respaldo_literales_coinciden", 1
            if fallback_rule == "keep_first_if_full_fails":
                sql, label, kept = _full_pass(rec, ag, final, calls, step, run_sql)
                exe = run_sql(sql) if sql.strip() else None
                if exe is None or not (exe.ok and exe.rows):
                    return n0, "conserva_primer_intento", kept
                return sql, label, kept
        # otherwise the full-schema pass runs as stored: it does not depend on the discarded attempt
    return _full_pass(rec, ag, final, calls, step, run_sql)


def _full_pass(rec: TurnRecord, ag: dict, final: str, calls: int, step, run_sql) -> tuple[str, str, int]:

    broken = False
    first = ag.get("first") or {}
    s1 = first.get("sql") or ""
    if s1.strip():
        accepted = bool(first.get("ok")) and (first.get("n_rows") or 0) > 0
        n1 = step(s1)
        if n1 != s1:
            exe = run_sql(n1)
            if exe.ok and exe.rows:
                if accepted:
                    return n1, "sql_aceptado_corregido", calls
                return n1, "evita_correccion", calls - (1 if ag.get("correction") else 0)
            broken = True  # the correction call would have seen another SQL: it cannot be replayed
        elif accepted:
            return final, "sin_cambio", calls
    nf = step(final)
    return nf, "no_simulable" if broken else ("final_corregido" if nf != final else "sin_cambio"), calls
