"""Estadísticas de corrección y EX tras turno anterior correcto o erróneo (004, T020; FR-012)."""

from __future__ import annotations

from schema_agent.factorial.corrections import correction_stats, ex_after_previous
from schema_agent.gate.stats import Ratio

from ._records import record

RECORDS = [
    # Diálogo 0: turno 1 sin corrección; turno 2 corregido de incorrecto a correcto; turno 3 sin cambio.
    record(0, 1, ex=1, first_sql="SELECT 1"),  # paso agéntico sin disparo
    record(0, 2, ex=1, first_sql="SELECT bad", final_sql="SELECT good", trigger="error", reason="corrected"),
    record(0, 3, ex=0, first_sql="SELECT same", final_sql="SELECT same", trigger="empty", reason="no_change"),
    # Diálogo 1: turno 1 corregido de correcto a incorrecto; turno 2 se conserva el primero (la corrección falla).
    record(1, 1, ex=0, first_sql="SELECT ok", final_sql="SELECT worse", trigger="empty", reason="corrected"),
    record(
        1, 2, ex=0, first_sql="SELECT x", final_sql="SELECT x", trigger="error", reason="kept_first_corrected_failed"
    ),
]
# EX del primer SQL (con la evaluación oficial, aquí simulada): bad ✗, same ✗, ok ✓, x ✗.
FIRST_EX = {"SELECT bad": False, "SELECT same": False, "SELECT ok": True, "SELECT x": False}


def first_ex(r) -> bool:
    return FIRST_EX[r.output.details["agentic"]["first"]["sql"]]


def test_correction_stats() -> None:
    s = correction_stats(RECORDS, first_ex)
    assert s.turns == 5
    assert s.corrected_turns == 4
    assert s.changed == 2  # el SQL final difiere del primero
    assert s.wrong_to_right == 1
    assert s.right_to_wrong == 1
    assert s.by_trigger == {"error": 2, "empty": 2}
    assert s.by_reason == {"first_ok": 1, "corrected": 2, "no_change": 1, "kept_first_corrected_failed": 1}
    d = s.to_dict()
    assert d["rate_pct"] == 80.0 and d["changed_pct"] == 40.0


def test_ex_after_previous() -> None:
    out = ex_after_previous(RECORDS)
    # Turnos t ≥ 2: (0,2) tras correcto → 1; (0,3) tras correcto → 0; (1,2) tras erróneo → 0.
    assert out == {"previous_correct": Ratio(1, 2), "previous_wrong": Ratio(0, 1)}


def test_single_call_records_have_no_corrections() -> None:
    plain = [record(0, 1, ex=1), record(0, 2, ex=0)]
    s = correction_stats(plain, first_ex)
    assert (s.turns, s.corrected_turns, s.changed) == (2, 0, 0)
    assert s.by_reason == {}
