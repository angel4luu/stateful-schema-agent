"""Funciones puras del flujo agéntico (004, T006; contracts/agentic.md): disparo, regla del SQL final y registro."""

from __future__ import annotations

import pytest

from schema_agent.agentic.steps import (
    AgenticTurn,
    Attempt,
    CorrectionStep,
    choose_final,
    message_of,
    trigger_of,
)
from schema_agent.agentic.types import CorrectionTrigger, FinalReason
from schema_agent.models import Execution

ROWS = Execution(ok=True, rows=[[1]])
EMPTY = Execution(ok=True, rows=[])
FAILED = Execution(ok=False, error="no such column: nme")
TIMEOUT = Execution(ok=False, error="interrupted", timed_out=True)


def attempt(sql: str, execution: Execution, parse_ok: bool = True) -> Attempt:
    return Attempt(sql=sql, execution=execution, parse_ok=parse_ok)


def step(trigger: CorrectionTrigger, second: Attempt) -> CorrectionStep:
    return CorrectionStep(trigger=trigger, message="m", attempt=second)


class TestTriggerOf:
    def test_empty_sql_is_error(self) -> None:
        assert trigger_of(Execution(ok=False, error="sin SQL"), "") == CorrectionTrigger.ERROR

    def test_failed_execution_is_error(self) -> None:
        assert trigger_of(FAILED, "SELECT nme FROM t") == CorrectionTrigger.ERROR

    def test_timeout(self) -> None:
        assert trigger_of(TIMEOUT, "SELECT * FROM t, t, t") == CorrectionTrigger.TIMEOUT

    def test_zero_rows_is_empty(self) -> None:
        assert trigger_of(EMPTY, "SELECT a FROM t WHERE 0") == CorrectionTrigger.EMPTY

    def test_rows_no_trigger(self) -> None:
        assert trigger_of(ROWS, "SELECT a FROM t") is None


class TestMessageOf:
    def test_error_message_is_the_engine_error(self) -> None:
        assert message_of(FAILED, CorrectionTrigger.ERROR) == "no such column: nme"

    def test_missing_sql_message(self) -> None:
        assert message_of(Execution(ok=False), CorrectionTrigger.ERROR) != ""

    def test_timeout_and_empty_messages_are_fixed(self) -> None:
        assert "time" in message_of(TIMEOUT, CorrectionTrigger.TIMEOUT).lower()
        assert "no rows" in message_of(EMPTY, CorrectionTrigger.EMPTY).lower()


class TestChooseFinal:
    first = attempt("SELECT nme FROM t", FAILED)

    def test_identical_sql_is_no_change(self) -> None:
        second = attempt("SELECT nme FROM t", FAILED)
        assert choose_final(self.first, step(CorrectionTrigger.ERROR, second)) == (
            "SELECT nme FROM t",
            FinalReason.NO_CHANGE,
        )

    def test_empty_correction_keeps_first(self) -> None:
        second = attempt("", Execution(ok=False, error="sin SQL"), parse_ok=False)
        assert choose_final(self.first, step(CorrectionTrigger.ERROR, second)) == (
            self.first.sql,
            FinalReason.KEPT_FIRST_CORRECTED_UNPARSABLE,
        )

    def test_unparsable_correction_keeps_first(self) -> None:
        second = attempt("SELEC name FRM t", FAILED, parse_ok=False)
        assert choose_final(self.first, step(CorrectionTrigger.ERROR, second))[1] == (
            FinalReason.KEPT_FIRST_CORRECTED_UNPARSABLE
        )

    def test_failing_correction_keeps_first(self) -> None:
        # Caso límite: el primer SQL devolvía cero filas y la corrección falla al ejecutarse.
        first = attempt("SELECT a FROM t WHERE 0", EMPTY)
        second = attempt("SELECT b FROM t", FAILED)
        assert choose_final(first, step(CorrectionTrigger.EMPTY, second)) == (
            first.sql,
            FinalReason.KEPT_FIRST_CORRECTED_FAILED,
        )

    def test_still_empty_after_empty_trigger_keeps_first(self) -> None:
        first = attempt("SELECT a FROM t WHERE x = 'A'", EMPTY)
        second = attempt("SELECT a FROM t WHERE x = 'a'", EMPTY)
        assert choose_final(first, step(CorrectionTrigger.EMPTY, second)) == (
            first.sql,
            FinalReason.KEPT_FIRST_CORRECTED_EMPTY,
        )

    def test_empty_result_after_error_is_accepted(self) -> None:
        second = attempt("SELECT name FROM t WHERE 0", EMPTY)
        assert choose_final(self.first, step(CorrectionTrigger.ERROR, second)) == (
            second.sql,
            FinalReason.CORRECTED,
        )

    def test_working_correction_is_accepted(self) -> None:
        second = attempt("SELECT name FROM t", ROWS)
        assert choose_final(self.first, step(CorrectionTrigger.ERROR, second)) == (
            "SELECT name FROM t",
            FinalReason.CORRECTED,
        )


class TestAgenticTurn:
    def test_first_ok_without_correction(self) -> None:
        first = attempt("SELECT a FROM t", ROWS)
        turn = AgenticTurn(first=first, correction=None, final_sql=first.sql, reason=FinalReason.FIRST_OK)
        assert turn.to_dict()["correction"] is None

    def test_correction_none_iff_first_ok(self) -> None:
        first = attempt("SELECT a FROM t", ROWS)
        with pytest.raises(ValueError):
            AgenticTurn(first=first, correction=None, final_sql=first.sql, reason=FinalReason.CORRECTED)
        second = attempt("SELECT b FROM t", ROWS)
        with pytest.raises(ValueError):
            AgenticTurn(
                first=first,
                correction=step(CorrectionTrigger.ERROR, second),
                final_sql=first.sql,
                reason=FinalReason.FIRST_OK,
            )

    def test_final_sql_is_one_of_the_attempts(self) -> None:
        first = attempt("SELECT a FROM t", FAILED)
        second = attempt("SELECT b FROM t", ROWS)
        with pytest.raises(ValueError):
            AgenticTurn(
                first=first,
                correction=step(CorrectionTrigger.ERROR, second),
                final_sql="SELECT c FROM t",
                reason=FinalReason.CORRECTED,
            )

    def test_to_dict_is_stable_and_compact(self) -> None:
        first = attempt("SELECT a FROM t", FAILED)
        second = attempt("SELECT b FROM t", Execution(ok=True, rows=[[i] for i in range(50)]))
        turn = AgenticTurn(
            first=first,
            correction=step(CorrectionTrigger.ERROR, second),
            final_sql=second.sql,
            reason=FinalReason.CORRECTED,
        )
        d = turn.to_dict()
        assert d == {
            "first": {
                "sql": "SELECT a FROM t",
                "ok": False,
                "n_rows": 0,
                "error": "no such column: nme",
                "timed_out": False,
                "parse_ok": True,
            },
            "correction": {
                "trigger": "error",
                "message": "m",
                "attempt": {
                    "sql": "SELECT b FROM t",
                    "ok": True,
                    "n_rows": 50,
                    "error": None,
                    "timed_out": False,
                    "parse_ok": True,
                },
            },
            "final_sql": "SELECT b FROM t",
            "reason": "corrected",
        }
        assert turn.to_dict() == d  # sin latencias: dos ejecuciones iguales dan el mismo registro
