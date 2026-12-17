"""Construcción de la entrada del turno (FR-005):
historial de preguntas y de consultas producidas, nunca las de referencia.
"""

from __future__ import annotations

from collections.abc import Sequence

from schema_agent.models import TurnInput


def build_turn_input(
    questions: Sequence[str],
    predicted_sql: Sequence[str],
    turn: int,
    schema_ddl: str,
    db_id: str,
) -> TurnInput:
    """Entrada del turno `turn` (1..n). `predicted_sql` son las consultas producidas en los turnos 1..turn-1
    (cadena vacía si un turno no produjo SQL). No recibe el SQL de referencia, así que no puede filtrarlo."""
    if not 1 <= turn <= len(questions):
        raise ValueError(f"turno {turn} fuera de 1..{len(questions)}")
    if len(predicted_sql) != turn - 1:
        raise ValueError(f"se esperaban {turn - 1} consultas producidas, hay {len(predicted_sql)}")
    return TurnInput(
        turn=turn,
        previous_questions=list(questions[: turn - 1]),
        previous_predicted_sql=list(predicted_sql),
        question=questions[turn - 1],
        schema_ddl=schema_ddl,
        db_id=db_id,
    )
