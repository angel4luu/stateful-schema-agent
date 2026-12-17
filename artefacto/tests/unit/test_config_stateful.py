"""B1-min, B2-min y C-min: método plantilla con dos estrategias (T021; R3–R5, R14, D1, contracts/configuracion.md)."""

from __future__ import annotations

import re

import pytest

from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import get_config
from schema_agent.configs.stateful import B1Min, B2Min, CarryOverView, CMin, MemoryView, StatefulConfig
from schema_agent.context.candidates import LexicalCandidates
from schema_agent.context.views import ACTIVE_MARK, ActiveFirstSchemaView, RestrictedSchemaView
from schema_agent.data.schema import DbSchema
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams
from schema_agent.state.state import StateTracker
from schema_agent.state.types import ParseStatus

from ._schemas import make_schema

SCHEMA = make_schema()
PARAMS = StateParams.load(DEFAULT_PARAMS_PATH)
MEMORY = re.compile(r" \(from turn \d+, unused for \d+ turns?\)")
QUESTIONS = ["Show singer names from France.", "And their ages?", "Which of them sang in a concert?", "How many?"]
HISTORY = [
    "SELECT name FROM singer WHERE country = 'France'",
    "SELECT name, age FROM singer WHERE country = 'France'",
    "SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id",
]


def schema_of(_db: str) -> DbSchema:
    return SCHEMA


def ti(turn: int, history: list[str] = HISTORY) -> TurnInput:
    return TurnInput(
        turn=turn,
        previous_questions=QUESTIONS[: turn - 1],
        previous_predicted_sql=history[: turn - 1],
        question=QUESTIONS[turn - 1],
        schema_ddl=SCHEMA.ddl,
        db_id="concert_toy",
    )


def make(cls: type[StatefulConfig], client: FakeClient | None = None) -> StatefulConfig:
    return cls(client=client or FakeClient(model="simulado"), params=PARAMS, schema_of=schema_of)


class TestElementViews:
    def test_carry_over_uses_only_last_sql(self) -> None:
        snap = CarryOverView(SqlElementExtractor(SCHEMA), PARAMS.theta).view(HISTORY)
        assert snap.memory is False
        assert snap.state.active_tables == frozenset({"singer", "singer_in_concert"})
        assert all(i.origin == 3 and i.age == 0 for i in snap.state.items.values())
        assert snap.details() == {"prev_parse_status": "ok"}

    def test_memory_view_replays_full_history(self) -> None:
        tracker = StateTracker(SqlElementExtractor(SCHEMA), PARAMS.theta)
        snap = MemoryView(tracker).view(HISTORY)
        tl = tracker.replay(HISTORY)
        assert snap.memory is True
        assert snap.state == tl.final and snap.trace == tl.traces[-1]
        d = snap.details()
        assert d["prev_parse_status"] == "ok"
        assert d["state"] == tl.final.to_dict() and d["trace"] == tl.traces[-1].to_dict()

    def test_first_turn_has_nothing(self) -> None:
        snap = CarryOverView(SqlElementExtractor(SCHEMA), PARAMS.theta).view([])
        assert not snap.state.items and snap.details() == {"prev_parse_status": None}
        snap = MemoryView(StateTracker(SqlElementExtractor(SCHEMA), PARAMS.theta)).view([])
        assert snap.details() == {"prev_parse_status": None, "state": {"version": 0, "items": []}, "trace": None}

    def test_unparseable_previous_sql(self) -> None:
        snap = CarryOverView(SqlElementExtractor(SCHEMA), PARAMS.theta).view(["SELEC x"])
        assert not snap.state.items and snap.prev_parse_status is ParseStatus.UNPARSEABLE


class TestStrategies:
    @pytest.mark.parametrize(
        ("cls", "element_view", "schema_view"),
        [
            (B1Min, CarryOverView, ActiveFirstSchemaView),
            (B2Min, MemoryView, ActiveFirstSchemaView),
            (CMin, MemoryView, RestrictedSchemaView),
        ],
    )
    def test_each_subclass_declares_only_its_two_strategies(
        self, cls: type[StatefulConfig], element_view: type, schema_view: type
    ) -> None:
        c = make(cls)
        assert isinstance(c.element_view(SCHEMA), element_view)
        assert isinstance(c.schema_view(), schema_view)
        own = {k for k in vars(cls) if not k.startswith("_")}
        assert own <= {"name", "label", "description", "element_view", "schema_view"}

    def test_c_min_uses_lexical_candidates_and_params(self) -> None:
        view = make(CMin).schema_view()
        assert isinstance(view, RestrictedSchemaView)
        r = view.build(SCHEMA, frozenset({"singer"}), "q").restricted
        assert r is not None and (r.depth, r.k, r.fallback) == (
            PARAMS.neighbour_depth,
            PARAMS.candidates_k,
            PARAMS.fallback,
        )
        assert isinstance(view._candidates, LexicalCandidates)

    @pytest.mark.parametrize(("name", "cls"), [("B1-min", B1Min), ("B2-min", B2Min), ("C-min", CMin)])
    def test_registered(self, name: str, cls: type[StatefulConfig]) -> None:
        c = get_config(name, client=FakeClient(model="simulado"))
        assert type(c) is cls and c.name == name and c.sprint == "S2"
        assert c.uses_predicted_sql is True
        assert c.params_sha256 == PARAMS.sha256 and len(c.prompt_sha256) == 64


class TestPrompts:
    @pytest.mark.parametrize("cls", [B1Min, B2Min, CMin])
    def test_one_call(self, cls: type[StatefulConfig]) -> None:
        fake = FakeClient(model="simulado", answers={"How many?": "SELECT count(*) FROM singer"})
        c = make(cls, fake)
        c.start_dialogue("concert_toy")
        out = c.answer(ti(4))
        assert fake.calls == 1 and len(out.llm_calls) == 1
        assert out.sql == "SELECT count(*) FROM singer"

    @pytest.mark.parametrize("cls", [B1Min, B2Min, CMin])
    def test_turn_one_equals_a0(self, cls: type[StatefulConfig]) -> None:
        client = FakeClient(model="simulado")
        assert make(cls, client).build_prompt(ti(1)) == ConfigA0(client=client).build_prompt(ti(1))

    def test_d1_b1_and_b2_differ_only_in_memory_at_turn_two(self) -> None:
        b1, b2 = make(B1Min).build_prompt(ti(2)), make(B2Min).build_prompt(ti(2))
        assert b1 != b2
        assert MEMORY.sub("", b2) == b1

    def test_block_and_active_first_schema(self) -> None:
        prompt = make(B2Min).build_prompt(ti(4))
        assert "Schema elements used earlier in this conversation:" in prompt
        assert "- singer.country = 'France' (from turn 1, unused for 1 turn)" in prompt
        assert prompt.index(ACTIVE_MARK) < prompt.index("CREATE TABLE stadium")
        assert prompt.index("SQL query predicted for the previous question:") < prompt.index("Schema elements")
        assert prompt.index("Schema elements") < prompt.index("Current question: How many?")

    def test_c_min_restricts_schema(self) -> None:
        prompt = make(CMin).build_prompt(ti(4))
        assert "CREATE TABLE singer " in prompt and "CREATE TABLE singer_in_concert" in prompt
        assert "CREATE TABLE museum" not in prompt and "CREATE TABLE stadium" not in prompt

    def test_no_reference_sql_reaches_the_configuration(self) -> None:
        """La entrada solo trae el historial predicho: cambiarlo cambia el prompt; nada más lo alimenta."""
        other = ["SELECT capacity FROM stadium", *HISTORY[1:]]
        assert make(B2Min).build_prompt(ti(3, other)) != make(B2Min).build_prompt(ti(3))
        assert "gold" not in TurnInput.__dataclass_fields__


class TestDetails:
    def test_keys_by_configuration(self) -> None:
        keys = {}
        for cls in (B1Min, B2Min, CMin):
            c = make(cls)
            c.start_dialogue("concert_toy")
            keys[cls.name] = set(c.answer(ti(3)).details)
        assert keys == {
            "B1-min": {"prev_parse_status", "state_block"},
            "B2-min": {"prev_parse_status", "state_block", "state", "trace"},
            "C-min": {"prev_parse_status", "state_block", "state", "trace", "restricted"},
        }

    def test_details_match_prompt_and_turn_one(self) -> None:
        c = make(CMin)
        out = c.answer(ti(1))
        assert out.details["state_block"] == "" and out.details["restricted"]["full_schema"] is True
        out = c.answer(ti(3))
        assert out.details["state_block"] in c.build_prompt(ti(3))
        assert out.details["restricted"]["tables"]["singer"] == "state"

    def test_parsed_sql_updates_state_whatever_its_execution(self) -> None:
        """FR-008: el estado solo depende del texto del SQL predicho; la configuración no ve su ejecución."""
        history = ["SELECT name FROM singer WHERE age > 'not a number'"]
        details = make(B2Min).answer(ti(2, history)).details
        assert details["prev_parse_status"] == "ok"
        assert {
            "kind": "value",
            "key": ["singer.age", ">", "not a number"],
            "origin": 1,
            "age": 0,
            "roles": [],
        } in details["state"]["items"]

    def test_stateless_between_dialogues(self) -> None:
        c = make(B2Min)
        first = c.answer(ti(3)).details
        c.start_dialogue("concert_toy")
        c.answer(ti(2, ["SELECT capacity FROM stadium"]))
        assert c.answer(ti(3)).details == first
