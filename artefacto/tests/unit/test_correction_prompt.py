"""Instrucción de corrección (004, T007; R2, FR-005): *prompt* de generación + bloque fijo."""

from __future__ import annotations

import hashlib

import pytest

from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS, DEFAULT_PATH, CorrectionPrompt
from schema_agent.agentic.types import CorrectionTrigger

TEMPLATE = "Previous attempt:\n{first_sql}\nProblem ({trigger}): {message}\nReturn one corrected query."


def test_build_appends_block_to_generation_prompt() -> None:
    cp = CorrectionPrompt(TEMPLATE)
    out = cp.build("GENERATION PROMPT", "SELECT nme FROM t", CorrectionTrigger.ERROR, "no such column: nme")
    assert out.startswith("GENERATION PROMPT")
    assert out.endswith(
        "Previous attempt:\nSELECT nme FROM t\nProblem (error): no such column: nme\nReturn one corrected query."
    )


def test_braces_in_sql_and_message_are_kept_literally() -> None:
    cp = CorrectionPrompt(TEMPLATE)
    out = cp.build("P", "SELECT '{x}' FROM t", CorrectionTrigger.EMPTY, "{message}")
    assert "SELECT '{x}' FROM t" in out
    assert out.count("{message}") == 1


def test_sha256_is_of_the_template() -> None:
    assert CorrectionPrompt(TEMPLATE).sha256 == hashlib.sha256(TEMPLATE.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("marker", ["{first_sql}", "{trigger}", "{message}"])
def test_missing_marker_is_rejected(marker: str) -> None:
    with pytest.raises(ValueError, match="marcador"):
        CorrectionPrompt(TEMPLATE.replace(marker, ""))


def test_empty_block_for_bounds() -> None:
    cp = CorrectionPrompt(TEMPLATE)
    # la cota usa la etiqueta de disparo más larga («timeout»), no la de «error» (revisión T028)
    assert cp.build("P", "", CorrectionTrigger.TIMEOUT, "") == "P\n\n" + cp.empty_block()
    assert CORRECTION_ALLOWANCE_TOKENS == 512


def test_default_template_loads() -> None:
    cp = CorrectionPrompt.load()
    assert cp.sha256 == hashlib.sha256(DEFAULT_PATH.read_bytes()).hexdigest()
