"""Inserción de las tres secciones en las plantillas congeladas (006, R4)."""

import pytest

from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.p import extract_sql
from schema_agent.configs.stateful import CMin
from schema_agent.inherit.section import insert_section, render_section
from schema_agent.inherit.types import (
    Action,
    ConstraintKind,
    Decision,
    Enumeration,
    EnumerationStatus,
    InheritedConstraint,
    InheritVariant,
)
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput
from unit._schemas import make_schema


def context() -> tuple[TurnInput, Enumeration, Decision]:
    ti = TurnInput(2, ["old"], ["SELECT age FROM singer"], "new", "SCHEMA", "concert_toy")
    en = Enumeration(
        EnumerationStatus.OK,
        ti.previous_predicted_sql[-1],
        (
            InheritedConstraint("C1", ConstraintKind.TABLE, "singer"),
            InheritedConstraint("C2", ConstraintKind.SELECT, "age"),
        ),
    )
    decision = Decision({"C1": Action.KEEP, "C2": Action.CHANGE}, {"C2": "name"}, True, None, "raw")
    return ti, en, decision


def test_anchor_in_real_prompts() -> None:
    ti, en, decision = context()
    a0 = ConfigA0(FakeClient(model="simulado")).build_prompt(ti)
    cmin = CMin(FakeClient(model="simulado"), schema_of=lambda _: make_schema()).build_prompt(ti)
    for base in (a0, cmin):
        result = insert_section(base, render_section(InheritVariant.V1, en, decision))
        assert result.index("Inherited constraints") < result.index("Current question:")
        assert result.count("Current question:") == 1
    with pytest.raises(ValueError):
        insert_section("no anchor", "section")
    with pytest.raises(ValueError):
        insert_section("Current question: x\nCurrent question: y", "section")


def test_variant_instructions_and_v2_sql_extraction() -> None:
    ti, en, decision = context()
    base = ConfigA0(FakeClient(model="simulado")).build_prompt(ti)
    v1 = insert_section(base, render_section(InheritVariant.V1, en, decision))
    assert all(word in v1.lower() for word in ("keep", "drop", "change", "edit the previous sql"))
    v3 = insert_section(base, render_section(InheritVariant.V3, en, decision))
    assert "edit the previous sql" not in v3.lower()
    v2 = insert_section(base, render_section(InheritVariant.V2, en, None), InheritVariant.V2)
    assert "C1:" in v2 and "C2:" in v2 and "decide" in v2.lower() and "edit" in v2.lower()
    assert "Answer only with the SQL query, with no explanation." not in v2
    assert "```sql" in v2
    assert extract_sql("C1: keep\nC2: drop\n```sql\nSELECT 1\n```") == "SELECT 1"


def test_decisions_name_each_constraint() -> None:
    """Revisión de US1: la sección de V1 y V3 dice qué es cada Cn, no solo su etiqueta."""
    _, en, decision = context()
    for variant in (InheritVariant.V1, InheritVariant.V3):
        section = render_section(variant, en, decision)
        assert "C1: table singer -> keep" in section
        assert "C2: select age -> change: name" in section
