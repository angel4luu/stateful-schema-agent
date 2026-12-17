"""Pasos del flujo agéntico como objetos inmutables y funciones puras (data-model.md, contracts/agentic.md).

`trigger_of` decide si hay corrección (FR-002) y `choose_final` aplica la regla del SQL final (FR-004); ninguna llama
al modelo ni a la base, de modo que se prueban sin dobles (SC-001).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from schema_agent.agentic.types import CorrectionTrigger, FinalReason
from schema_agent.models import Execution

MISSING_SQL_MESSAGE = "The response contained no SQL query."
TIMEOUT_MESSAGE = "The query did not finish within the time limit."
EMPTY_MESSAGE = "The query ran without errors but returned no rows."


@dataclass(frozen=True, slots=True)
class Attempt:
    """Un SQL del turno, su ejecución (solo lectura) y si se analiza (R4)."""

    sql: str
    execution: Execution
    parse_ok: bool

    def to_dict(self) -> dict[str, Any]:
        """Registro compacto: sin filas ni latencia, para que dos ejecuciones iguales den el mismo registro."""
        return {
            "sql": self.sql,
            "ok": self.execution.ok,
            "n_rows": len(self.execution.rows),
            "error": self.execution.error,
            "timed_out": self.execution.timed_out,
            "parse_ok": self.parse_ok,
        }


@dataclass(frozen=True, slots=True)
class CorrectionStep:
    trigger: CorrectionTrigger
    message: str
    attempt: Attempt

    def to_dict(self) -> dict[str, Any]:
        return {"trigger": self.trigger.value, "message": self.message, "attempt": self.attempt.to_dict()}


@dataclass(frozen=True, slots=True)
class AgenticTurn:
    """Lo que el turno agéntico deja en `details["agentic"]` (FR-009)."""

    first: Attempt
    correction: CorrectionStep | None
    final_sql: str
    reason: FinalReason

    def __post_init__(self) -> None:
        if (self.correction is None) != (self.reason is FinalReason.FIRST_OK):
            raise ValueError(
                f"motivo {self.reason} incompatible con {'sin' if self.correction is None else 'con'} corrección"
            )
        candidates = {self.first.sql} | ({self.correction.attempt.sql} if self.correction else set())
        if self.final_sql not in candidates:
            raise ValueError("el SQL final debe ser el primero o el corregido")

    def to_dict(self) -> dict[str, Any]:
        return {
            "first": self.first.to_dict(),
            "correction": self.correction.to_dict() if self.correction else None,
            "final_sql": self.final_sql,
            "reason": self.reason.value,
        }


def trigger_of(execution: Execution, sql: str) -> CorrectionTrigger | None:
    """Error (incluido SQL vacío), tiempo agotado o cero filas disparan la corrección; con filas, no."""
    if not sql.strip():
        return CorrectionTrigger.ERROR
    if not execution.ok:
        return CorrectionTrigger.TIMEOUT if execution.timed_out else CorrectionTrigger.ERROR
    return None if execution.rows else CorrectionTrigger.EMPTY


def message_of(execution: Execution, trigger: CorrectionTrigger) -> str:
    """Mensaje para la corrección: el error del motor, o un aviso fijo para tiempo agotado y cero filas."""
    if trigger is CorrectionTrigger.TIMEOUT:
        return TIMEOUT_MESSAGE
    if trigger is CorrectionTrigger.EMPTY:
        return EMPTY_MESSAGE
    return execution.error or MISSING_SQL_MESSAGE


def choose_final(first: Attempt, correction: CorrectionStep) -> tuple[str, FinalReason]:
    """Regla del SQL final (FR-004): el corregido salvo que sea igual, vacío, no analizable, falle o siga vacío."""
    second = correction.attempt
    if second.sql == first.sql:
        return first.sql, FinalReason.NO_CHANGE
    if not second.sql.strip() or not second.parse_ok:
        return first.sql, FinalReason.KEPT_FIRST_CORRECTED_UNPARSABLE
    if not second.execution.ok:
        return first.sql, FinalReason.KEPT_FIRST_CORRECTED_FAILED
    if correction.trigger is CorrectionTrigger.EMPTY and not second.execution.rows:
        return first.sql, FinalReason.KEPT_FIRST_CORRECTED_EMPTY
    return second.sql, FinalReason.CORRECTED
