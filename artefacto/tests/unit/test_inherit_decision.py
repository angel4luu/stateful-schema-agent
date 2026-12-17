"""Respuesta de decisión y llamada separada (006, R5)."""

import pytest

from schema_agent.inherit.decision import DecisionParser, DecisionStep
from schema_agent.inherit.types import ConstraintKind, Enumeration, EnumerationStatus, InheritedConstraint
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput


def enumeration() -> Enumeration:
    return Enumeration(
        EnumerationStatus.OK,
        "SELECT age FROM singer",
        tuple(InheritedConstraint(f"C{i}", ConstraintKind.CONDITION, f"singer.age > {i}") for i in range(1, 4)),
    )


def test_valid_parser() -> None:
    parsed = DecisionParser.parse("```text\n C1 : KEEP\nC2: drop\nC3: change: age > 30\n```", enumeration())
    assert parsed.valid and parsed.changes == {"C3": "age > 30"}
    branched = Enumeration(
        EnumerationStatus.OK, "SQL", (InheritedConstraint("R1.C2", ConstraintKind.TABLE, "singer", 1),)
    )
    assert DecisionParser.parse("R1.C2: keep", branched).valid


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("C1: keep\nC2: drop", "missing"),
        ("C1: keep\nC2: drop\nC3: keep\nC4: keep", "extra"),
        ("C1: keep\nC1: keep\nC2: drop\nC3: keep", "duplicate"),
        ("C1: keep\nC2: maybe\nC3: keep", "label"),
        ("C1: keep\nC2: drop\nC3: change:", "empty"),
        ("", "empty"),
    ],
)
def test_invalid_parser(raw: str, reason: str) -> None:
    result = DecisionParser.parse(raw, enumeration())
    assert not result.valid and result.reason == reason


def test_decision_step_prompt_and_call() -> None:
    class Scripted(FakeClient):
        prompt = ""

        def pick(self, prompt: str) -> str:
            self.prompt = prompt
            return "C1: keep\nC2: drop\nC3: change: age > 30"

    client = Scripted(model="simulado")
    ti = TurnInput(2, ["first"], ["SELECT age FROM singer"], "second", "SECRET DDL", "concert_toy")
    decision, call = DecisionStep(
        client,
        "Previous questions:\n{previous_questions}\n"
        "Previous SQL: {previous_sql}\nCurrent question: {question}\n"
        "Constraints:\n{constraints}",
    ).decide(ti, enumeration())
    assert decision.valid and call.model == "simulado"
    assert all(piece in client.prompt for piece in ["1. first", "SELECT age FROM singer", "second", "C1: condition"])
    assert "SECRET DDL" not in client.prompt
