"""A-min y A-min-estado de extremo a extremo en el arnés (004, T010): historial = SQL final, procedencia del estado,
reproducibilidad y reanudación tras un turno corregido (US1, escenarios 3 y 4; FR-007, FR-008, FR-018)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from schema_agent.agentic.corrector import CorrectionPrompt
from schema_agent.configs.base import get_config
from schema_agent.configs.p import extract_sql
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.data.schema import get_schema
from schema_agent.harness.runner import RunStopped, new_run, run_dialogues
from schema_agent.llm.client import RawResponse
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.store import RunStore
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.params import StateParams
from schema_agent.state.state import StateTracker

BROKEN = "SELECT no_such_column_xyz FROM {table}"


@dataclass
class CorrectingClient(FakeClient):
    """Primer intento: SQL roto en los turnos de `broken`, referencia en el resto; corrección: la referencia."""

    gold: dict[str, str] = field(default_factory=dict)
    broken: dict[str, str] = field(default_factory=dict)
    marker: str = ""

    def _call(self, prompt: str) -> RawResponse:
        self.answers = self.gold if self.marker in prompt else {**self.gold, **self.broken}
        return super()._call(prompt)


@pytest.fixture(scope="module")
def dialogue(sparc_root):
    dialogues = sample_dialogues(draw_sample("train", 10, 2026, sparc_root), sparc_root)
    return next(d for d in dialogues if d.n_turns >= 3)


def make_client(d) -> CorrectingClient:
    table = get_schema(d.db_id).tables[0]
    marker = CorrectionPrompt.load().empty_block().strip().splitlines()[0]
    return CorrectingClient(
        model="simulado",
        gold=dict(zip(d.questions, d.gold_sql, strict=True)),
        broken={d.questions[1]: BROKEN.format(table=table)},
        marker=marker,
    )


def run(tmp_path, name: str, config_name: str, d, sparc_root) -> RunStore:
    client = make_client(d)
    config = get_config(config_name, client=client)
    store = RunStore(name, tmp_path / "runs", tmp_path / "res")
    saved = new_run(name, config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    store.write_run(saved)
    run_dialogues(config, [d], store, saved, OfficialMetrics(sparc_root), sparc_root)
    return store


def stable(records) -> list[dict[str, Any]]:
    """Lo que debe coincidir entre ejecuciones: entradas, SQL, detalles y ejecución (sin latencias ni fechas)."""
    out = []
    for r in sorted(records, key=lambda r: (r.dialogue_index, r.turn)):
        out.append(
            {
                "turn": r.turn,
                "input": r.input,
                "sql": r.output.sql,
                "details": r.output.details,
                "n_calls": len(r.output.llm_calls),
                "ok": r.execution.ok,
                "ex": r.ex,
            }
        )
    return out


@pytest.mark.parametrize("config_name", ["A-min", "A-min-estado"])
def test_history_is_final_sql(tmp_path, dialogue, sparc_root, config_name):
    recs = sorted(run(tmp_path, "h", config_name, dialogue, sparc_root).read_turns(), key=lambda r: r.turn)
    corrected = recs[1]
    assert corrected.output.details["agentic"]["reason"] == "corrected"
    assert corrected.output.details["agentic"]["first"]["sql"].startswith("SELECT no_such_column_xyz")
    gold = extract_sql(dialogue.gold_sql[1])  # sin el «;» final, como cualquier respuesta
    assert corrected.output.sql == gold
    assert len(corrected.output.llm_calls) == 2
    assert recs[2].input["previous_predicted_sql"][-1] == gold  # el primer SQL no entra


def test_state_provenance_from_final_sql(tmp_path, dialogue, sparc_root):
    recs = sorted(run(tmp_path, "p", "A-min-estado", dialogue, sparc_root).read_turns(), key=lambda r: r.turn)
    tracker = StateTracker(SqlElementExtractor(get_schema(dialogue.db_id)), StateParams.load().theta)
    timeline = tracker.replay([r.output.sql for r in recs])
    for r in recs:
        assert r.output.details["state"] == timeline.states[r.turn - 1].to_dict()


def test_two_runs_identical(tmp_path, dialogue, sparc_root):
    a = run(tmp_path, "a", "A-min-estado", dialogue, sparc_root).read_turns()
    b = run(tmp_path, "b", "A-min-estado", dialogue, sparc_root).read_turns()
    assert stable(a) == stable(b)


def test_resume_after_corrected_turn(tmp_path, dialogue, sparc_root):
    reference = stable(run(tmp_path, "ref", "A-min-estado", dialogue, sparc_root).read_turns())

    def stop_after_turn_2(record) -> None:
        if record.turn == 2:
            raise RuntimeError("parada simulada")

    client = make_client(dialogue)
    config = get_config("A-min-estado", client=client)
    store = RunStore("r", tmp_path / "runs", tmp_path / "res")
    saved = new_run("r", config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    store.write_run(saved)
    with pytest.raises(RunStopped):
        run_dialogues(
            config, [dialogue], store, saved, OfficialMetrics(sparc_root), sparc_root, on_turn=stop_after_turn_2
        )
    assert len(store.read_turns()) == 2

    client2 = make_client(dialogue)
    config2 = get_config("A-min-estado", client=client2)
    run_dialogues(config2, [dialogue], store, store.read_run(), OfficialMetrics(sparc_root), sparc_root)
    assert stable(store.read_turns()) == reference
