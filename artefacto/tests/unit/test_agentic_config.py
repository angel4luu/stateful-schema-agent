"""`AgenticConfig`, A-min y A-min-estado (004, T008; contracts/agentic.md, FR-002–FR-005, FR-009, R5)."""

from __future__ import annotations

import hashlib

import pytest

from fixtures.scripted import ScriptedClient
from schema_agent.agentic.config import AgenticConfig, AMin, AMinState
from schema_agent.agentic.corrector import CorrectionPrompt
from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.base import catalogue, get_config
from schema_agent.configs.stateful import CMin
from schema_agent.data.schema import DbSchema
from schema_agent.llm.client import BudgetExceeded, ContextOverflow
from schema_agent.models import Execution, TurnInput
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams

from ._schemas import make_schema

SCHEMA = make_schema()
TEMPLATE = "Previous attempt:\n{first_sql}\nProblem ({trigger}): {message}\nReturn one corrected query."
QUESTIONS = ["Show singer names from France.", "And their ages?"]
HISTORY = ["SELECT name FROM singer WHERE country = 'France'"]
GOOD = "SELECT name, age FROM singer WHERE country = 'France'"
BAD = "SELECT nme, age FROM singer WHERE country = 'France'"
EMPTY_SQL = "SELECT name, age FROM singer WHERE country = 'france'"
RESULTS = {
    GOOD: Execution(ok=True, rows=[["Ana", 30]]),
    BAD: Execution(ok=False, error="no such column: nme"),
    EMPTY_SQL: Execution(ok=True, rows=[]),
}


def schema_of(_db: str) -> DbSchema:
    return SCHEMA


def executor(_db_id: str, sql: str) -> Execution:
    return RESULTS.get(sql, Execution(ok=False, error="unknown"))


def ti(turn: int = 2) -> TurnInput:
    return TurnInput(
        turn=turn,
        previous_questions=QUESTIONS[: turn - 1],
        previous_predicted_sql=HISTORY[: turn - 1],
        question=QUESTIONS[turn - 1],
        schema_ddl=SCHEMA.ddl,
        db_id="concert_toy",
    )


def fenced(sql: str) -> str:
    return f"```sql\n{sql}\n```"


def a_min(client: ScriptedClient, template: str = TEMPLATE) -> AgenticConfig:
    cfg = AgenticConfig(
        inner=ConfigA0(client),
        client=client,
        executor=executor,
        corrector=CorrectionPrompt(template),
        extractor_for=lambda _db: SqlElementExtractor(SCHEMA),
    )
    cfg.start_dialogue("concert_toy")
    return cfg


def a_min_state(client: ScriptedClient) -> AgenticConfig:
    inner = CMin(client=client, params=StateParams.load(DEFAULT_PARAMS_PATH), schema_of=schema_of)
    cfg = AgenticConfig(
        inner=inner,
        client=client,
        executor=executor,
        corrector=CorrectionPrompt(TEMPLATE),
        extractor_for=lambda _db: SqlElementExtractor(SCHEMA),
    )
    cfg.start_dialogue("concert_toy")
    return cfg


class TestLoop:
    def test_rows_no_correction(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(GOOD)])
        out = a_min(client).answer(ti())
        assert out.sql == GOOD
        assert len(out.llm_calls) == 1 and client.calls == 1
        assert out.details["agentic"]["reason"] == "first_ok"
        assert out.details["agentic"]["correction"] is None

    def test_error_one_correction_with_sql_and_message(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(BAD), fenced(GOOD)])
        out = a_min(client).answer(ti())
        assert out.sql == GOOD
        assert len(out.llm_calls) == 2
        generation, correction = client.prompts
        assert correction.startswith(generation)
        assert BAD in correction[len(generation) :]
        assert "no such column: nme" in correction
        agentic = out.details["agentic"]
        assert agentic["reason"] == "corrected"
        assert agentic["correction"]["trigger"] == "error"
        assert agentic["first"]["sql"] == BAD

    def test_empty_result_triggers_correction(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(EMPTY_SQL), fenced(GOOD)])
        out = a_min(client).answer(ti())
        assert out.details["agentic"]["correction"]["trigger"] == "empty"
        assert out.sql == GOOD

    def test_never_more_than_one_correction(self) -> None:
        # La corrección se analiza pero falla al ejecutarse (el ejecutor simulado no la conoce): no hay segunda.
        client = ScriptedClient(model="simulado", script=[fenced(BAD), fenced("SELECT name FROM singer")])
        out = a_min(client).answer(ti())
        assert client.calls == 2
        assert out.sql == BAD
        assert out.details["agentic"]["reason"] == "kept_first_corrected_failed"
        assert out.raw_response == fenced(BAD)  # la respuesta guardada es la del SQL final (revisión T028)

    def test_unparsable_correction_keeps_first(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(BAD), "SELEC name FRM WHERE"])
        out = a_min(client).answer(ti())
        assert out.sql == BAD
        assert out.details["agentic"]["reason"] == "kept_first_corrected_unparsable"

    def test_state_config_corrects_with_its_own_prompt(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(BAD), fenced(GOOD)])
        out = a_min_state(client).answer(ti())
        generation, correction = client.prompts
        assert correction.startswith(generation)  # mismo bloque de estado y subesquema restringido
        assert out.details["state_block"] and out.details["state_block"] in correction
        assert "restricted" in out.details and "state" in out.details
        assert out.details["agentic"]["reason"] == "corrected"


class TestBudgetAndContext:
    def test_reserve_stops_before_any_call(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(GOOD), fenced(GOOD)])
        cfg = a_min(client)
        tokens = client.count_tokens(cfg.build_prompt(ti()))
        client.budget_usd = client.max_call_cost_usd(tokens) * 1.5  # cabe la generación, no las dos llamadas
        with pytest.raises(BudgetExceeded):
            cfg.answer(ti())
        assert client.calls == 0

    def test_reserve_allows_turn_when_both_calls_fit(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(GOOD)])
        client.budget_usd = 1.0
        assert a_min(client).answer(ti()).sql == GOOD

    def test_generation_overflow_is_not_a_budget_stop(self) -> None:
        # Revisión T028: un turno que no cabe en la ventana se registra como desbordamiento (como en A0), no para
        # la ejecución por el límite de gasto.
        client = ScriptedClient(model="simulado", script=[fenced(GOOD)])
        cfg = a_min(client)
        tokens = client.count_tokens(cfg.build_prompt(ti()))
        client.context_limit = tokens - 1
        client.budget_usd = client.max_call_cost_usd(tokens) * 1.5
        with pytest.raises(ContextOverflow):
            cfg.answer(ti())
        assert client.calls == 0

    def test_correction_overflow_keeps_first(self) -> None:
        client = ScriptedClient(model="simulado", script=[fenced(BAD)])
        cfg = a_min(client)
        client.context_limit = client.count_tokens(cfg.build_prompt(ti())) + 2
        out = cfg.answer(ti())
        assert out.sql == BAD
        assert len(out.llm_calls) == 1
        assert out.details["agentic"]["reason"] == "kept_first_correction_overflow"


class TestIdentity:
    def test_attributes(self) -> None:
        client = ScriptedClient(model="simulado")
        cfg = a_min(client)
        assert cfg.version == "1"
        assert cfg.uses_predicted_sql is True
        assert cfg.params_sha256 == ""
        assert cfg.build_prompt(ti()) == ConfigA0(client).build_prompt(ti())
        assert "langgraph" in cfg.deps

    def test_prompt_sha256_combines_inner_and_correction(self) -> None:
        client = ScriptedClient(model="simulado")
        base = a_min(client)
        other_block = a_min(client, TEMPLATE + " Only SQL.")
        expected = hashlib.sha256(
            (ConfigA0(client).prompt_sha256 + CorrectionPrompt(TEMPLATE).sha256).encode("utf-8")
        ).hexdigest()
        assert base.prompt_sha256 == expected
        assert other_block.prompt_sha256 != base.prompt_sha256

    def test_state_config_keeps_state_params_hash(self) -> None:
        client = ScriptedClient(model="simulado")
        assert a_min_state(client).params_sha256 == StateParams.load(DEFAULT_PARAMS_PATH).sha256


class TestRegistry:
    def test_registered_configs(self) -> None:
        client = ScriptedClient(model="simulado")
        a = get_config("A-min", client=client)
        s = get_config("A-min-estado", client=client)
        assert isinstance(a, AMin) and isinstance(a.inner, ConfigA0)
        assert isinstance(s, AMinState) and isinstance(s.inner, CMin)
        assert (a.name, s.name) == ("A-min", "A-min-estado")

    def test_catalogue_entries(self) -> None:
        entries = {e.name: e for e in catalogue()}
        assert entries["A-min"].sprint == "S3" and entries["A-min"].built
        assert entries["A-min-estado"].label == "A-min + estado"
