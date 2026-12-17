"""Registros de turno sintéticos para las pruebas de factorial/ (004)."""

from __future__ import annotations

from typing import Any

from schema_agent.models import ConfigOutput, Execution, LLMCall, TurnRecord


def call(usd: float = 0.001) -> LLMCall:
    return LLMCall(model="simulado", model_version="s", input_tokens=10, output_tokens=5, latency_s=0.0, cost_usd=usd)


def record(
    dialogue: int,
    turn: int,
    ex: int,
    qm: int | None = None,
    first_sql: str | None = None,
    final_sql: str = "SELECT 1",
    trigger: str | None = None,
    reason: str = "first_ok",
    calls: int = 1,
    details: dict[str, Any] | None = None,
) -> TurnRecord:
    """Un turno; con `trigger`, un paso agéntico con corrección (primer SQL `first_sql`, SQL final `final_sql`)."""
    extra = dict(details or {})
    if trigger is not None or first_sql is not None or reason != "first_ok":
        first = first_sql if first_sql is not None else final_sql
        attempt = {"sql": first, "ok": True, "n_rows": 1, "error": None, "timed_out": False, "parse_ok": True}
        correction = None
        if trigger is not None:
            second = {**attempt, "sql": final_sql if final_sql != first else first}
            correction = {"trigger": trigger, "message": "m", "attempt": second}
        extra["agentic"] = {"first": attempt, "correction": correction, "final_sql": final_sql, "reason": reason}
    return TurnRecord(
        run_id="r",
        dialogue_index=dialogue,
        db_id="db",
        turn=turn,
        input={},
        output=ConfigOutput(sql=final_sql, raw_response="", llm_calls=[call() for _ in range(calls)], details=extra),
        gold_sql="SELECT 1",
        execution=Execution(ok=True, rows=[[1]]),
        status="ok",
        qm=ex if qm is None else qm,
        ex=ex,
    )
