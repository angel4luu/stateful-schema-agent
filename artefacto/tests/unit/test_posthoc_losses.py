"""Análisis posterior de turnos perdidos (005, tras la compuerta): estratos por subesquema completo o incompleto."""

from __future__ import annotations

import pytest

from schema_agent.models import ConfigOutput, Execution, TurnRecord
from schema_agent.posthoc.losses import LossAnalysis, error_kind, summary_markdown


def rec(run: str, d: int, t: int, ex: int, error: str | None = None, reason: str = "first_ok") -> TurnRecord:
    details = {"agentic": {"reason": reason}, "restricted": {"full_schema": False}}
    return TurnRecord(
        run_id=run, dialogue_index=d, db_id="db", turn=t, input={},
        output=ConfigOutput(sql="SELECT 1", raw_response="", llm_calls=[], details=details),
        gold_sql="SELECT 1", execution=Execution(ok=error is None, error=error), status="ok", qm=ex, ex=ex,
    )  # fmt: skip


def test_error_kind() -> None:
    assert error_kind(rec("b", 0, 1, 0)) == "ok"
    assert error_kind(rec("b", 0, 1, 0, "no such column: T2.x")) == "no_such_column"
    assert error_kind(rec("b", 0, 1, 0, "no such table: y")) == "no_such_table"
    assert error_kind(rec("b", 0, 1, 0, "syntax error")) == "other"


def test_strata_and_lost_description() -> None:
    # diálogo 0: t2 perdido con tabla ausente (error de columna); t3 ganado con subesquema completo
    # diálogo 1: t2 ambos bien; t3 ambos mal; t1 no cuenta (t ≥ 2)
    a = [
        rec("a", 0, 1, 1),
        rec("a", 0, 2, 1),
        rec("a", 0, 3, 0),
        rec("a", 1, 1, 0),
        rec("a", 1, 2, 1),
        rec("a", 1, 3, 0),
    ]
    b = [
        rec("b", 0, 1, 1), rec("b", 0, 2, 0, "no such column: c.x", "no_change"), rec("b", 0, 3, 1),
        rec("b", 1, 1, 1), rec("b", 1, 2, 1), rec("b", 1, 3, 0),
    ]  # fmt: skip
    rep = LossAnalysis({(0, 2): ("cars",)}, lambda k: {"cars"} if k == (0, 2) else set()).analyze(a, b).to_dict()
    assert rep["posthoc"] is True
    t = rep["t2"]
    assert t["all"]["turns"] == 4 and t["all"]["net"] == 0
    assert t["subschema_incomplete"] == {
        "turns": 1, "cells": {"ambos_bien": 0, "perdido": 1, "ganado": 0, "ambos_mal": 0},
        "ex_a_pct": 100.0, "ex_b_pct": 0.0, "net": -1, "diff_pp": -100.0,
    }  # fmt: skip
    assert t["subschema_complete"]["net"] == 1
    assert rep["lost"]["turns"] == {"total": 1, "subschema_incomplete": 1}
    assert rep["lost"]["error_b"] == {"no_such_column": 1}
    assert rep["lost"]["agentic_reason_b"] == {"no_change": 1}
    assert rep["missing_tables_origin"] == {"earlier_reference": 1}
    assert "Falta una tabla" in summary_markdown(rep)


def test_rejects_unpaired_runs() -> None:
    with pytest.raises(ValueError):
        LossAnalysis({}, lambda k: set()).analyze([rec("a", 0, 1, 1)], [rec("b", 1, 1, 1)])


def test_summary_shows_token_ratio_when_present() -> None:
    a = [rec("a", 0, 1, 1), rec("a", 0, 2, 1)]
    b = [rec("b", 0, 1, 1), rec("b", 0, 2, 1)]
    rep = LossAnalysis({}, lambda k: set()).analyze(a, b).to_dict()
    tr = {"ratio": 0.4, "ratio_low": 0.39, "ratio_high": 0.41, "ex": {"diff_pp": 0.5, "low_pp": -1.0, "high_pp": 2.0}}
    assert "Razón de tokens B/A 0.4000" in summary_markdown({**rep, "token_ratio": tr})
    assert "Razón de tokens" not in summary_markdown(rep)
