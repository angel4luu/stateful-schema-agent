"""Closed variants and serializable records for examples and value lookup."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any, Literal


class FewshotVariant(StrEnum):
    V1 = "V1"
    V2 = "V2"
    V3 = "V3"

    @property
    def k(self) -> int:
        return 6 if self is self.V2 else 3

    def query_text(self, question: str, previous_question: str | None = None) -> str:
        return f"{previous_question} | {question}" if self is self.V3 and previous_question else question


@dataclass(frozen=True, slots=True)
class BankItem:
    dialogue_index: int
    turn: int
    db_id: str
    question: str
    sql: str
    prev_question: str | None = None
    prev_sql: str | None = None

    def __post_init__(self) -> None:
        if self.turn < 1 or (self.turn == 1) != (self.prev_question is None and self.prev_sql is None):
            raise ValueError("previous turn context must occur exactly for followups")
        if self.turn >= 2 and (not self.prev_question or not self.prev_sql):
            raise ValueError("followups need both previous question and SQL")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class RetrievalItem:
    dialogue_index: int
    turn: int
    db_id: str
    cosine: float
    question: str = ""
    sql: str = ""
    prev_question: str | None = None
    prev_sql: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "dialogue_index": self.dialogue_index,
            "turn": self.turn,
            "db_id": self.db_id,
            "cosine": self.cosine,
        }
        if self.turn >= 2:
            data["prev_question"] = self.prev_question
            data["prev_sql"] = self.prev_sql
        return data


@dataclass(frozen=True, slots=True)
class Retrieval:
    variant: FewshotVariant
    group: Literal["first", "followup"]
    items: tuple[RetrievalItem, ...]

    def __post_init__(self) -> None:
        if self.group not in ("first", "followup") or len(self.items) > self.variant.k:
            raise ValueError("invalid retrieval group or too many examples")

    @property
    def short(self) -> bool:
        return len(self.items) < self.variant.k

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant": self.variant.value,
            "group": self.group,
            "items": [item.to_dict() for item in self.items],
            "short": self.short,
        }


@dataclass(frozen=True, slots=True)
class ValueFix:
    stage: Literal["generation", "correction"]
    column: str
    literal: str
    value: str | None
    status: Literal["exact", "replaced", "ambiguous", "no_match", "no_table", "unparseable"]

    def __post_init__(self) -> None:
        if (
            self.stage not in ("generation", "correction")
            or (self.value is not None) != (self.status == "replaced")
            or self.status not in ("exact", "replaced", "ambiguous", "no_match", "no_table", "unparseable")
        ):
            raise ValueError("invalid value fix")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
