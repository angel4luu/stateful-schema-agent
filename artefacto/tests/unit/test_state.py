"""SchemaState.apply y StateTracker.replay (T005; R3, 001, casos de aceptación 1–3 de US1, SC-001)."""

from __future__ import annotations

import json
from collections.abc import Iterable

import pytest

from schema_agent.state.elements import Elements, SqlElementExtractor
from schema_agent.state.state import SchemaState, StateTimeline, StateTracker, Trace
from schema_agent.state.types import ItemKind, ParseStatus, Role

from ._schemas import make_schema

T, C, V, J = ItemKind.TABLE, ItemKind.COLUMN, ItemKind.VALUE, ItemKind.JOIN


def el(
    tables: Iterable[str],
    columns: dict[str, set[Role]] | None = None,
    values: Iterable[tuple[str, str, str]] = (),
    joins: Iterable[tuple[str, str]] = (),
    sql: str = "SELECT …",
) -> Elements:
    return Elements(
        sql=sql,
        parse_status=ParseStatus.OK,
        tables=frozenset(tables),
        columns={k: frozenset(v) for k, v in (columns or {}).items()},
        values=frozenset(values),
        joins=frozenset(joins),
    )


def run(steps: list[Elements], theta: int = 2) -> tuple[list[SchemaState], list[Trace]]:
    states, traces = [SchemaState.empty()], []
    for turn, e in enumerate(steps, start=1):
        s, tr = states[-1].apply(e, turn, theta)
        states.append(s)
        traces.append(tr)
    return states, traces


def keys(state: SchemaState) -> set[tuple[ItemKind, object]]:
    return set(state.items)


SINGER = el({"singer"}, {"singer.name": {Role.SELECT}})


class TestAddKeepAge:
    def test_empty_state(self) -> None:
        s = SchemaState.empty()
        assert s.version == 0
        assert dict(s.items) == {}
        assert s.active_tables == frozenset()

    def test_add_with_origin_and_age_zero(self) -> None:
        s, tr = SchemaState.empty().apply(SINGER, 1, 2)
        assert s.version == 1
        assert keys(s) == {(T, "singer"), (C, "singer.name")}
        item = s.items[(C, "singer.name")]
        assert (item.origin, item.age, item.roles) == (1, 0, frozenset({Role.SELECT}))
        assert tr.added == ((T, "singer"), (C, "singer.name"))
        assert tr.kept == tr.aged == tr.retired == ()
        assert tr.reset is False and tr.parse_status is ParseStatus.OK

    def test_keep_resets_age_keeps_origin_takes_last_roles(self) -> None:
        states, traces = run(
            [SINGER, el({"singer"}, {"singer.age": {Role.SELECT}}), el({"singer"}, {"singer.name": {Role.FILTER}})]
        )
        item = states[3].items[(C, "singer.name")]
        assert (item.origin, item.age, item.roles) == (1, 0, frozenset({Role.FILTER}))
        assert (C, "singer.name") in traces[2].kept
        assert (T, "singer") in traces[2].kept

    def test_unused_items_age(self) -> None:
        states, traces = run([SINGER, el({"singer"}, {"singer.age": {Role.ORDER}})])
        assert states[2].items[(C, "singer.name")].age == 1
        assert traces[1].aged == ((C, "singer.name"),)

    def test_acceptance_2_element_from_t_minus_2_kept_with_age_1(self) -> None:
        """Un elemento de SQL_t−2 ausente en SQL_t−1 sigue con edad 1 y su origen (θ = 2)."""
        v = ("singer.country", "=", "France")
        steps = [
            el({"singer"}, {"singer.name": {Role.SELECT}, "singer.country": {Role.FILTER}}, values=[v]),
            el({"singer"}, {"singer.name": {Role.SELECT}}),
        ]
        states, _ = run(steps, theta=2)
        assert (states[2].items[(V, v)].age, states[2].items[(V, v)].origin) == (1, 1)
        assert (states[2].items[(C, "singer.country")].age, states[2].items[(C, "singer.country")].origin) == (1, 1)


class TestRetire:
    @pytest.mark.parametrize("theta", [1, 2, 3])
    def test_retired_when_age_exceeds_theta(self, theta: int) -> None:
        steps = [SINGER] + [el({"singer"}, {"singer.age": {Role.SELECT}})] * (theta + 1)
        states, traces = run(steps, theta)
        assert states[1 + theta].items[(C, "singer.name")].age == theta
        assert (C, "singer.name") not in states[2 + theta].items
        assert (C, "singer.name") in traces[1 + theta].retired

    def test_cascade_with_table(self) -> None:
        """Al retirarse una tabla, se retiran sus columnas, valores y uniones."""
        join = ("singer.singer_id", "singer_in_concert.singer_id")
        first = el(
            {"singer", "singer_in_concert"},
            {"singer.name": {Role.SELECT}, "singer_in_concert.concert_id": {Role.FILTER}},
            values=[("singer_in_concert.concert_id", "=", "1")],
            joins=[join],
        )
        states, traces = run([first, SINGER, SINGER, SINGER], theta=2)
        last = states[4]
        assert (T, "singer_in_concert") not in last.items
        assert all("singer_in_concert" not in json.dumps(i.to_dict()) for i in last.items.values())
        assert {(T, "singer_in_concert"), (J, join)} <= set(traces[3].retired)

    def test_reset_when_no_shared_table(self) -> None:
        """Caso 3: SQL_t sin tablas en común con el estado → se retira todo lo que no aparece en SQL_t."""
        stadium = el({"stadium"}, {"stadium.capacity": {Role.SELECT}})
        states, traces = run([SINGER, stadium])
        assert keys(states[2]) == {(T, "stadium"), (C, "stadium.capacity")}
        assert traces[1].reset is True
        assert set(traces[1].retired) == {(T, "singer"), (C, "singer.name")}
        assert traces[1].aged == ()
        assert all(i.origin == 2 for i in states[2].items.values())

    def test_no_reset_when_a_table_is_shared(self) -> None:
        both = el({"singer", "stadium"}, {"stadium.capacity": {Role.SELECT}})
        states, traces = run([SINGER, both])
        assert traces[1].reset is False
        assert (C, "singer.name") in states[2].items

    def test_no_reset_from_empty_state(self) -> None:
        _, traces = run([SINGER])
        assert traces[0].reset is False


class TestNotApplied:
    @pytest.mark.parametrize(
        "bad",
        [
            Elements(sql="SELEC x", parse_status=ParseStatus.UNPARSEABLE, error="parse error"),
            Elements(sql="", parse_status=ParseStatus.EMPTY),
        ],
    )
    def test_state_unchanged_and_traced(self, bad: Elements) -> None:
        s1, _ = SchemaState.empty().apply(SINGER, 1, 2)
        s2, tr = s1.apply(bad, 2, 2)
        assert s2 == s1
        assert s2.version == 1
        assert tr.turn == 2 and tr.sql == bad.sql and tr.parse_status is bad.parse_status
        assert tr.reset is False
        assert tr.added == tr.kept == tr.aged == tr.retired == ()


class TestImmutability:
    def test_apply_does_not_modify_receiver(self) -> None:
        s1, _ = SchemaState.empty().apply(SINGER, 1, 2)
        before = json.dumps(s1.to_dict())
        s1.apply(el({"stadium"}), 2, 2)
        s1.apply(el({"singer"}, {"singer.age": {Role.SELECT}}), 2, 2)
        assert json.dumps(s1.to_dict()) == before

    def test_items_are_read_only(self) -> None:
        s, _ = SchemaState.empty().apply(SINGER, 1, 2)
        with pytest.raises(TypeError):
            s.items[(T, "x")] = s.items[(T, "singer")]  # type: ignore[index]


SQL_HISTORY = [
    "SELECT name FROM singer WHERE country = 'France'",
    "SELECT name, age FROM singer WHERE country = 'France' ORDER BY age",
    "SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id",
    "SELEC broken",
    "SELECT name, capacity FROM stadium",
    "",
    "SELECT count(*) FROM stadium WHERE capacity > 5000",
]


class TestTracker:
    @pytest.fixture
    def tracker(self) -> StateTracker:
        return StateTracker(SqlElementExtractor(make_schema()), theta=2)

    def test_replay_matches_step_by_step(self, tracker: StateTracker) -> None:
        tl = tracker.replay(SQL_HISTORY)
        assert isinstance(tl, StateTimeline)
        assert len(tl.states) == len(SQL_HISTORY) + 1 and len(tl.traces) == len(SQL_HISTORY)
        assert tl.states[0] == SchemaState.empty()
        ex = SqlElementExtractor(make_schema())
        state = SchemaState.empty()
        for turn, sql in enumerate(SQL_HISTORY, start=1):
            state, trace = state.apply(ex.extract(sql), turn, 2)
            assert tl.states[turn] == state and tl.traces[turn - 1] == trace
        assert tl.final == state

    def test_trace_statuses(self, tracker: StateTracker) -> None:
        tl = tracker.replay(SQL_HISTORY)
        assert [t.parse_status for t in tl.traces] == [
            ParseStatus.OK,
            ParseStatus.OK,
            ParseStatus.OK,
            ParseStatus.UNPARSEABLE,
            ParseStatus.OK,
            ParseStatus.EMPTY,
            ParseStatus.OK,
        ]
        assert tl.traces[4].reset is True

    def test_acceptance_1_reproducible(self, tracker: StateTracker) -> None:
        """Caso 1 y SC-001: construir dos veces da estados y trazas idénticos en cada turno."""
        other = StateTracker(SqlElementExtractor(make_schema()), theta=2)
        a, b = tracker.replay(SQL_HISTORY), other.replay(SQL_HISTORY)
        assert json.dumps(a.to_dict()) == json.dumps(b.to_dict())
        assert a == b

    def test_empty_history(self, tracker: StateTracker) -> None:
        tl = tracker.replay([])
        assert tl.states == (SchemaState.empty(),) and tl.traces == ()

    def test_serialisation_shape(self, tracker: StateTracker) -> None:
        d = tracker.replay(SQL_HISTORY[:2]).states[2].to_dict()
        assert d["version"] == 2
        assert {"kind": "value", "key": ["singer.country", "=", "France"], "origin": 1, "age": 0, "roles": []} in d[
            "items"
        ]
        assert {"kind": "column", "key": "singer.age", "origin": 2, "age": 0, "roles": ["order", "select"]} in d[
            "items"
        ]
        json.dumps(d)


def test_state_package_depends_only_on_data() -> None:
    """Dependencias en un solo sentido (R14): state/ no importa de context/, configs/, gate/ ni del arnés."""
    import ast
    from pathlib import Path

    import schema_agent.state as pkg

    forbidden = ("context", "configs", "gate", "harness", "llm", "ui", "metrics", "runlog", "cli")
    for path in Path(pkg.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("schema_agent."):
                assert node.module.split(".")[1] not in forbidden, (path.name, node.module)
