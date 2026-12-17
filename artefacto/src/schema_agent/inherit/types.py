"""Closed values and serializable records for inherited SQL constraints (006)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ConstraintKind(StrEnum):
    TABLE = "table"
    CONDITION = "condition"
    HAVING = "having"
    GROUP = "group"
    ORDER = "order"
    SELECT = "select"


class EnumerationStatus(StrEnum):
    OK = "ok"
    FIRST_TURN = "first_turn"
    EMPTY = "empty"
    UNPARSEABLE = "unparseable"
    NO_CONSTRAINTS = "no_constraints"


class Action(StrEnum):
    KEEP = "keep"
    DROP = "drop"
    CHANGE = "change"


class InheritVariant(StrEnum):
    V1 = "V1"
    V2 = "V2"
    V3 = "V3"


@dataclass(frozen=True, slots=True)
class InheritedConstraint:
    id: str
    kind: ConstraintKind
    text: str
    branch: int | None = None

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("constraint text must not be empty")

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind.value, "text": self.text, "branch": self.branch}


@dataclass(frozen=True, slots=True)
class Enumeration:
    status: EnumerationStatus
    previous_sql: str
    constraints: tuple[InheritedConstraint, ...] = ()
    error: str | None = None

    def __post_init__(self) -> None:
        if bool(self.constraints) != (self.status is EnumerationStatus.OK):
            raise ValueError("constraints must be nonempty exactly when status is ok")

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "previous_sql": self.previous_sql,
            "constraints": [item.to_dict() for item in self.constraints],
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class Decision:
    labels: dict[str, Action] = field(default_factory=dict)
    changes: dict[str, str] = field(default_factory=dict)
    valid: bool = False
    reason: str | None = None
    raw: str = ""

    def __post_init__(self) -> None:
        changed = {key for key, action in self.labels.items() if action is Action.CHANGE}
        if set(self.changes) != changed or any(not value.strip() for value in self.changes.values()):
            raise ValueError("each change requires nonempty text")

    def to_dict(self) -> dict[str, Any]:
        return {
            "labels": {key: value.value for key, value in self.labels.items()},
            "changes": dict(self.changes),
            "valid": self.valid,
            "reason": self.reason,
            "raw": self.raw,
        }
