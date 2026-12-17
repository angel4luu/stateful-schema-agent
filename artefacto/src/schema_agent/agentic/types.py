"""Valores cerrados del flujo agéntico (data-model.md de 004; R14: sin cadenas mágicas)."""

from __future__ import annotations

from enum import StrEnum


class CorrectionTrigger(StrEnum):
    """Motivo de la corrección (FR-002): error de ejecución (incluido SQL vacío), tiempo agotado o cero filas."""

    ERROR = "error"
    TIMEOUT = "timeout"
    EMPTY = "empty"


class FinalReason(StrEnum):
    """Por qué el SQL final es el que es (FR-004)."""

    FIRST_OK = "first_ok"
    CORRECTED = "corrected"
    NO_CHANGE = "no_change"
    KEPT_FIRST_CORRECTED_FAILED = "kept_first_corrected_failed"
    KEPT_FIRST_CORRECTED_UNPARSABLE = "kept_first_corrected_unparsable"
    KEPT_FIRST_CORRECTED_EMPTY = "kept_first_corrected_empty"
    KEPT_FIRST_CORRECTION_OVERFLOW = "kept_first_correction_overflow"
