"""Grafo de LangGraph del flujo agéntico (004, T009; R12): topología fija, caminos y sin *checkpointer*."""

from __future__ import annotations

from typing import Any

import pytest

from fixtures.scripted import ScriptedClient
from schema_agent.agentic.corrector import CorrectionPrompt
from schema_agent.agentic.graph import NODES, RECURSION_LIMIT, GraphDeps, build_graph
from schema_agent.configs.a0 import ConfigA0
from schema_agent.models import Execution, TurnInput

GOOD, BAD = "SELECT name FROM singer", "SELECT nme FROM singer"
TEMPLATE = "Previous attempt:\n{first_sql}\nProblem ({trigger}): {message}"
TI = TurnInput(
    turn=1, previous_questions=[], previous_predicted_sql=[], question="Singer names?", schema_ddl="", db_id="db"
)


def executor(_db: str, sql: str) -> Execution:
    return Execution(ok=True, rows=[["a"]]) if sql == GOOD else Execution(ok=False, error="no such column: nme")


def graph(script: list[str]) -> Any:
    client = ScriptedClient(model="simulado", script=[f"```sql\n{s}\n```" for s in script])
    inner = ConfigA0(client)
    deps = GraphDeps(
        generate=inner.answer,
        prompt=inner.build_prompt,
        client=client,
        executor=executor,
        corrector=CorrectionPrompt(TEMPLATE),
        parse_ok=lambda _db, sql: sql.upper().startswith("SELECT "),
    )
    return build_graph(deps), client


def path(compiled: Any) -> list[str]:
    steps = compiled.stream({"turn_input": TI}, stream_mode="updates", config={"recursion_limit": RECURSION_LIMIT})
    return [name for update in steps for name in update]


def test_topology_is_fixed() -> None:
    g = graph([GOOD])[0].get_graph()
    assert sorted(g.nodes) == sorted(["__start__", "__end__", *NODES])
    assert {(e.source, e.target, e.conditional) for e in g.edges} == {
        ("__start__", "generate", False),
        ("generate", "execute", False),
        ("execute", "correct", True),
        ("execute", "choose", True),
        ("correct", "execute", True),
        ("correct", "choose", True),  # solo si la corrección no cabe en la ventana de contexto
        ("choose", "__end__", False),
    }


def test_no_checkpointer() -> None:
    assert graph([GOOD])[0].checkpointer is None


def test_path_without_trigger() -> None:
    compiled, client = graph([GOOD])
    assert path(compiled) == ["generate", "execute", "choose"]
    assert client.calls == 1


def test_path_with_accepted_correction() -> None:
    compiled, client = graph([BAD, GOOD])
    assert path(compiled) == ["generate", "execute", "correct", "execute", "choose"]
    assert client.calls == 2


def test_path_with_rejected_correction_still_one_correction() -> None:
    compiled, client = graph([BAD, "SELECT x FROM singer"])
    assert path(compiled) == ["generate", "execute", "correct", "execute", "choose"]
    assert client.calls == 2


def test_result_and_input_not_mutated() -> None:
    compiled, _ = graph([BAD, GOOD])
    state = {"turn_input": TI}
    result = compiled.invoke(state, config={"recursion_limit": RECURSION_LIMIT})
    assert state == {"turn_input": TI}
    turn = result["turn"]
    assert turn.final_sql == GOOD and turn.reason == "corrected"
    with pytest.raises(AttributeError):
        turn.first.sql = "x"  # objetos inmutables en el estado del grafo


def test_recursion_limit_fits_longest_path_only() -> None:
    assert len(["generate", "execute", "correct", "execute", "choose"]) + 1 == RECURSION_LIMIT


def test_missing_sql_message_is_english_block_text() -> None:
    # Revisión T028: sin SQL en la primera respuesta, la corrección recibe el aviso fijo en inglés.
    from schema_agent.agentic.steps import MISSING_SQL_MESSAGE

    compiled, client = graph(["", GOOD])
    compiled.invoke({"turn_input": TI}, config={"recursion_limit": RECURSION_LIMIT})
    assert MISSING_SQL_MESSAGE in client.prompts[1]
    assert "sin SQL" not in client.prompts[1]
