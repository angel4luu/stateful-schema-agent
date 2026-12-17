"""Reproducción sin modelo del subesquema (005, tras la compuerta): no llama al modelo y mide G1(b) por parámetros."""

from __future__ import annotations

from dataclasses import replace

from fixtures.scripted import ScriptedClient
from schema_agent.models import ConfigOutput, Execution, TurnRecord
from schema_agent.posthoc.replay import replay_recall
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams

from .test_agentic_config import QUESTIONS, schema_of


def rec(turn: int, history: list[str]) -> TurnRecord:
    return TurnRecord(
        run_id="r", dialogue_index=0, db_id="concert_toy", turn=turn,
        input={"turn": turn, "previous_questions": QUESTIONS[: turn - 1], "previous_predicted_sql": history,
               "question": QUESTIONS[turn - 1]},
        output=ConfigOutput(sql="SELECT name FROM singer", raw_response="", llm_calls=[]),
        gold_sql="SELECT name FROM singer", execution=Execution(ok=True), status="ok", qm=1, ex=1,
    )  # fmt: skip


def test_replay_counts_recall_without_calling_the_model() -> None:
    client = ScriptedClient(model="simulado", script=[])
    params = replace(StateParams.load(DEFAULT_PARAMS_PATH), neighbour_depth=2, candidates_k=5)
    out = replay_recall([rec(1, []), rec(2, ["SELECT name FROM singer"])], schema_of, params, client)
    assert client.calls == 0
    assert (out["turns"], out["incomplete"], out["recall_pct"]) == (1, 0, 100.0)
    assert out["tables_per_turn"] >= 1 and out["prompt_chars_per_turn"] > 0
