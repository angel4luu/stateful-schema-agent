"""Valores de los StrEnum del flujo agéntico (data-model.md de 004)."""

from schema_agent.agentic.types import CorrectionTrigger, FinalReason


def test_correction_trigger_values() -> None:
    assert [t.value for t in CorrectionTrigger] == ["error", "timeout", "empty"]


def test_final_reason_values() -> None:
    assert [r.value for r in FinalReason] == [
        "first_ok",
        "corrected",
        "no_change",
        "kept_first_corrected_failed",
        "kept_first_corrected_unparsable",
        "kept_first_corrected_empty",
        "kept_first_correction_overflow",
    ]


def test_enums_are_strings() -> None:
    assert CorrectionTrigger.EMPTY == "empty"
    assert FinalReason.FIRST_OK == "first_ok"
