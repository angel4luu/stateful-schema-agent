"""Configuración P (T022: FR-001, R9)."""

import pytest

from schema_agent.configs.base import get_config
from schema_agent.configs.p import ConfigP, extract_sql
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput


def ti(turn=3, prev_sql=("SELECT a FROM t", "SELECT b FROM t")):
    return TurnInput(
        turn=turn,
        previous_questions=["Show all stadiums.", "Which ones hold more than 5000?"][: turn - 1],
        previous_predicted_sql=list(prev_sql)[: turn - 1],
        question="What is their average capacity?",
        schema_ddl='CREATE TABLE "stadium" ("Stadium_ID" int, PRIMARY KEY ("Stadium_ID"));',
        db_id="concert_singer",
    )


def test_prompt_has_numbered_previous_questions_current_question_and_schema_only():
    p = ConfigP(client=FakeClient(model="simulado"))
    prompt = p.build_prompt(ti())
    assert "1. Show all stadiums." in prompt
    assert "2. Which ones hold more than 5000?" in prompt
    assert "What is their average capacity?" in prompt
    assert 'CREATE TABLE "stadium"' in prompt
    assert "SELECT a FROM t" not in prompt and "SELECT b FROM t" not in prompt
    assert prompt.index("Which ones hold") < prompt.index("What is their average capacity?")


def test_prompt_ignores_previous_predicted_sql():
    p = ConfigP(client=FakeClient(model="simulado"))
    assert p.build_prompt(ti(prev_sql=("X1", "X2"))) == p.build_prompt(ti(prev_sql=("Y1", "Y2")))


def test_first_turn_prompt_states_no_previous_questions():
    p = ConfigP(client=FakeClient(model="simulado"))
    prompt = p.build_prompt(ti(turn=1))
    assert "1. " not in prompt.split("Current question")[0].split("Previous questions")[-1]


def test_exactly_one_call_and_sql_extracted():
    fake = FakeClient(model="simulado", answers={"average capacity": "SELECT avg(Capacity) FROM stadium"})
    p = get_config("P", client=fake)
    p.start_dialogue("concert_singer")
    out = p.answer(ti())
    assert fake.calls == 1 and len(out.llm_calls) == 1
    assert out.sql == "SELECT avg(Capacity) FROM stadium"
    assert "```" in out.raw_response


@pytest.mark.parametrize(
    "text,expected",
    [
        ("```sql\nSELECT 1;\n```\nmore\n```sql\nSELECT 2\n```", "SELECT 1"),
        ("Here:\n```\nSELECT x FROM t\n```", "SELECT x FROM t"),
        ("SELECT name FROM singer;", "SELECT name FROM singer"),
        ("   ", ""),
        ("```sql\n```", ""),
    ],
)
def test_extract_sql(text, expected):
    assert extract_sql(text) == expected


def test_empty_response_gives_empty_sql():
    fake = FakeClient(model="simulado", fixed_sql="")
    out = ConfigP(client=fake).answer(ti())
    assert out.sql == ""


def test_version_and_prompt_fingerprint():
    p = ConfigP(client=FakeClient(model="simulado"))
    assert p.name == "P" and p.version
    assert len(p.prompt_sha256) == 64
