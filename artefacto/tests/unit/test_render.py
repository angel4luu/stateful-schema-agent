"""StateRenderer.render (T011; R4, D1)."""

from __future__ import annotations

import dataclasses
import re

import pytest

from schema_agent.state.elements import Elements, SqlElementExtractor
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams
from schema_agent.state.render import HEADER, StateRenderer
from schema_agent.state.state import SchemaState, StateTracker
from schema_agent.state.types import ParseStatus, Role

from ._schemas import make_schema

PARAMS = StateParams.load(DEFAULT_PARAMS_PATH)
MEMORY = re.compile(r" \(from turn \d+, unused for \d+ turns?\)")

HISTORY = [
    "SELECT name FROM singer WHERE country = 'France'",
    "SELECT T1.name, T1.age FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id "
    "WHERE T1.age > 30 ORDER BY T1.age",
]


@pytest.fixture
def state() -> SchemaState:
    return StateTracker(SqlElementExtractor(make_schema()), theta=2).replay(HISTORY).final


def test_block_with_memory(state: SchemaState) -> None:
    text = StateRenderer(PARAMS).render(state, with_memory=True)
    assert text.split("\n") == [
        HEADER,
        PARAMS.instruction,
        "Tables:",
        "- singer (from turn 1, unused for 0 turns)",
        "- singer_in_concert (from turn 2, unused for 0 turns)",
        "Columns:",
        "- singer.age [select, filter, order] (from turn 2, unused for 0 turns)",
        "- singer.name [select] (from turn 1, unused for 0 turns)",
        "- singer.country [filter] (from turn 1, unused for 1 turn)",
        "Filter values:",
        "- singer.age > 30 (from turn 2, unused for 0 turns)",
        "- singer.country = 'France' (from turn 1, unused for 1 turn)",
        "Joins:",
        "- singer.singer_id = singer_in_concert.singer_id (from turn 2, unused for 0 turns)",
    ]


def test_without_memory_differs_only_by_annotation(state: SchemaState) -> None:
    """D1: B1-min y B2-min comparten representación; solo cambia la anotación de origen y edad."""
    r = StateRenderer(PARAMS)
    with_mem, without = r.render(state, with_memory=True), r.render(state, with_memory=False)
    assert "from turn" not in without
    assert MEMORY.sub("", with_mem) == without


def test_order_by_age_then_alphabetical(state: SchemaState) -> None:
    lines = StateRenderer(PARAMS).render(state, with_memory=False).split("\n")
    cols = lines[lines.index("Columns:") + 1 : lines.index("Filter values:")]
    assert cols == ["- singer.age [select, filter, order]", "- singer.name [select]", "- singer.country [filter]"]


def test_empty_state_gives_empty_block() -> None:
    assert StateRenderer(PARAMS).render(SchemaState.empty(), with_memory=True) == ""


def test_empty_list_is_shown_as_none() -> None:
    e = Elements(sql="SELECT count(*) FROM singer", parse_status=ParseStatus.OK, tables=frozenset({"singer"}))
    state, _ = SchemaState.empty().apply(e, 1, 2)
    lines = StateRenderer(PARAMS).render(state, with_memory=False).split("\n")
    assert lines[2:] == [
        "Tables:",
        "- singer",
        "Columns:",
        "- (none)",
        "Filter values:",
        "- (none)",
        "Joins:",
        "- (none)",
    ]


def test_values_quote_text_not_numbers() -> None:
    e = Elements(
        sql="…",
        parse_status=ParseStatus.OK,
        tables=frozenset({"singer"}),
        columns={"singer.name": frozenset({Role.FILTER})},
        values=frozenset({("singer.name", "like", "%O'Neil%"), ("singer.name", "in", "12.5")}),
    )
    state, _ = SchemaState.empty().apply(e, 1, 2)
    text = StateRenderer(PARAMS).render(state, with_memory=False)
    assert "- singer.name in 12.5" in text
    assert "- singer.name like '%O''Neil%'" in text


def test_fields_and_instruction_come_from_params(state: SchemaState) -> None:
    p = dataclasses.replace(PARAMS, fields=("tables", "joins"), instruction="Use them.")
    lines = StateRenderer(p).render(state, with_memory=False).split("\n")
    assert lines[1] == "Use them."
    assert [x for x in lines[2:] if x.endswith(":")] == ["Tables:", "Joins:"]


def test_unknown_render_variant_rejected() -> None:
    with pytest.raises(ValueError, match="render_variant"):
        StateRenderer(dataclasses.replace(PARAMS, render_variant="prose_v9"))


@pytest.mark.parametrize("text", ["Infinity", "inf", "NaN", "1e5", "1E-3", "0x10", " 12"])
def test_text_that_only_looks_numeric_is_quoted(text: str) -> None:
    """Revisión de T043, hallazgo 4: solo los literales numéricos de SQL van sin comillas."""
    e = Elements(
        sql="…",
        parse_status=ParseStatus.OK,
        tables=frozenset({"singer"}),
        columns={"singer.name": frozenset({Role.FILTER})},
        values=frozenset({("singer.name", "=", text), ("singer.name", "=", "-2.50")}),
    )
    state, _ = SchemaState.empty().apply(e, 1, 2)
    out = StateRenderer(PARAMS).render(state, with_memory=False)
    assert f"- singer.name = '{text}'" in out
    assert "- singer.name = -2.50" in out
