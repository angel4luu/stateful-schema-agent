"""Contratos de tipos de las restricciones heredadas (006)."""

import pytest

from schema_agent.inherit.types import (
    Action,
    ConstraintKind,
    Decision,
    Enumeration,
    EnumerationStatus,
    InheritedConstraint,
    InheritVariant,
)


def test_closed_values() -> None:
    assert {x.value for x in ConstraintKind} == {"table", "condition", "having", "group", "order", "select"}
    assert {x.value for x in EnumerationStatus} == {"ok", "first_turn", "empty", "unparseable", "no_constraints"}
    assert {x.value for x in Action} == {"keep", "drop", "change"}
    assert {x.value for x in InheritVariant} == {"V1", "V2", "V3"}


def test_invariants_and_serialization() -> None:
    with pytest.raises(ValueError):
        InheritedConstraint("C1", ConstraintKind.TABLE, "", None)
    item = InheritedConstraint("C1", ConstraintKind.TABLE, "singer", None)
    assert item.to_dict() == {"id": "C1", "kind": "table", "text": "singer", "branch": None}
    with pytest.raises(ValueError):
        Enumeration(EnumerationStatus.OK, "SELECT 1", ())
    with pytest.raises(ValueError):
        Enumeration(EnumerationStatus.EMPTY, "", (item,))
    enumeration = Enumeration(EnumerationStatus.OK, "SELECT * FROM singer", (item,))
    assert enumeration.to_dict() == {
        "status": "ok",
        "previous_sql": "SELECT * FROM singer",
        "constraints": [item.to_dict()],
        "error": None,
    }
    with pytest.raises(ValueError):
        Decision({"C1": Action.CHANGE}, {"C1": ""}, True, None, "")
    decision = Decision({"C1": Action.CHANGE}, {"C1": "singer.age > 30"}, True, None, "C1: change")
    assert decision.to_dict() == {
        "labels": {"C1": "change"},
        "changes": {"C1": "singer.age > 30"},
        "valid": True,
        "reason": None,
        "raw": "C1: change",
    }
