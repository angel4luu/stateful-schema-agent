"""Configuración A0: P v2 literal + SQL_t−1 (T020; R4, contracts/configuracion.md)."""

from __future__ import annotations

from pathlib import Path

from schema_agent.configs.a0 import TEMPLATE_PATH, ConfigA0
from schema_agent.configs.base import catalogue, get_config
from schema_agent.configs.p import TEMPLATE_PATH as P_TEMPLATE
from schema_agent.configs.p import ConfigP
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput

SECTION = ["", "SQL query predicted for the previous question:", "{previous_sql}"]


def ti(turn: int = 3, prev_sql: tuple[str, ...] = ("SELECT a FROM t", "SELECT b FROM t")) -> TurnInput:
    return TurnInput(
        turn=turn,
        previous_questions=["Show all stadiums.", "Which ones hold more than 5000?"][: turn - 1],
        previous_predicted_sql=list(prev_sql)[: turn - 1],
        question="What is their average capacity?",
        schema_ddl='CREATE TABLE "stadium" ("Stadium_ID" int, PRIMARY KEY ("Stadium_ID"));',
        db_id="concert_singer",
    )


def test_template_is_p_v2_plus_one_section() -> None:
    p_lines = P_TEMPLATE.read_text(encoding="utf-8").split("\n")
    a0_lines = Path(TEMPLATE_PATH).read_text(encoding="utf-8").split("\n")
    i = a0_lines.index(SECTION[1]) - 1
    assert a0_lines[i : i + 3] == SECTION
    assert a0_lines[:i] + a0_lines[i + 3 :] == p_lines  # todas las líneas de P v2, en orden y sin cambios
    assert a0_lines[i - 1] == "{previous_questions}"  # la sección va tras las preguntas anteriores


def test_prompt_is_p_prompt_plus_previous_sql() -> None:
    client = FakeClient(model="simulado")
    p_prompt, a0_prompt = ConfigP(client=client).build_prompt(ti()), ConfigA0(client=client).build_prompt(ti())
    section = "\nSQL query predicted for the previous question:\nSELECT b FROM t\n"
    assert section in a0_prompt
    assert a0_prompt.replace(section, "", 1) == p_prompt
    assert "SELECT a FROM t" not in a0_prompt  # solo SQL_t−1


def test_first_turn_shows_none() -> None:
    prompt = ConfigA0(client=FakeClient(model="simulado")).build_prompt(ti(turn=1))
    assert "SQL query predicted for the previous question:\n(none)\n" in prompt


def test_empty_previous_sql_shows_none() -> None:
    prompt = ConfigA0(client=FakeClient(model="simulado")).build_prompt(ti(turn=2, prev_sql=("",)))
    assert "SQL query predicted for the previous question:\n(none)\n" in prompt


def test_one_call_and_registered() -> None:
    fake = FakeClient(model="simulado", answers={"average capacity": "SELECT avg(capacity) FROM stadium"})
    a0 = get_config("A0", client=fake)
    a0.start_dialogue("concert_singer")
    out = a0.answer(ti())
    assert fake.calls == 1 and len(out.llm_calls) == 1
    assert out.sql == "SELECT avg(capacity) FROM stadium"
    assert out.details == {}
    assert a0.uses_predicted_sql is True
    assert len(a0.prompt_sha256) == 64 and a0.params_sha256 == ""
    entry = next(e for e in catalogue() if e.name == "A0")
    assert (entry.built, entry.sprint) == (True, "S2")
