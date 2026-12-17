"""Entrada del turno con historial predicho (T021: FR-005, SC-001)."""

import pytest

from schema_agent.harness.turn_input import build_turn_input
from schema_agent.models import Dialogue

D = Dialogue("train", 0, "db", ["q1", "q2", "q3"], ["GOLD1", "GOLD2", "GOLD3"])


def test_turn_t_plus_1_has_predicted_sql_of_1_to_t():
    ti = build_turn_input(D.questions, ["PRED1", "PRED2"], 3, "DDL", D.db_id)
    assert ti.turn == 3
    assert ti.previous_questions == ["q1", "q2"]
    assert ti.previous_predicted_sql == ["PRED1", "PRED2"]
    assert ti.question == "q3"
    assert ti.schema_ddl == "DDL"


def test_empty_prediction_is_kept_as_empty_string():
    ti = build_turn_input(D.questions, ["PRED1", ""], 3, "DDL", D.db_id)
    assert ti.previous_predicted_sql == ["PRED1", ""]


def test_first_turn_has_no_history():
    ti = build_turn_input(D.questions, [], 1, "DDL", D.db_id)
    assert ti.previous_questions == [] and ti.previous_predicted_sql == []


def test_never_contains_gold_sql():
    ti = build_turn_input(D.questions, ["PRED1", "PRED2"], 3, "DDL", D.db_id)
    assert not any(g in ti.to_json() for g in D.gold_sql)


def test_requires_one_prediction_per_previous_turn():
    with pytest.raises(ValueError):
        build_turn_input(D.questions, ["PRED1"], 3, "DDL", D.db_id)
