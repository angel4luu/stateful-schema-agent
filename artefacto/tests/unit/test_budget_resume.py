"""Límite de gasto y reanudación (T030: SC-006, FR-013)."""

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.data.schema import get_schema
from schema_agent.harness.runner import RunStopped, new_run, run_dialogues
from schema_agent.harness.turn_input import build_turn_input
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.store import RunStore


def one_turn_budget(config, client, d, sparc_root):
    """Límite en el que cabe exactamente el primer turno: la cota del primer prompt (el segundo es más largo)."""
    ti = build_turn_input(d.questions, [], 1, get_schema(d.db_id, sparc_root).ddl, d.db_id)
    return client.max_call_cost_usd(client.count_tokens(config.build_prompt(ti))) * 1.001


@pytest.fixture(scope="module")
def dialogues(sparc_root):
    return sample_dialogues(draw_sample("train", 5, 2026, sparc_root), sparc_root)


def test_low_budget_stops_before_exceeding_and_resume_continues(tmp_path, dialogues, sparc_root):
    store = RunStore("r", tmp_path / "runs", tmp_path / "res")
    client = FakeClient.with_gold(dialogues)
    config = ConfigP(client=client)
    metrics = OfficialMetrics(sparc_root)
    run = new_run(
        "r",
        config,
        client,
        {"path": "m", "sha256": "x"},
        budget_usd=one_turn_budget(config, client, dialogues[0], sparc_root),
    )
    store.write_run(run)

    with pytest.raises(RunStopped) as e:
        run_dialogues(config, dialogues, store, run, metrics, sparc_root)
    assert e.value.state == "stopped_budget"
    saved = store.read_run()
    assert saved.state == "stopped_budget"
    assert saved.spent_usd <= saved.budget_usd
    done = store.read_turns()
    assert len(done) == 1
    calls_before = client.calls
    assert calls_before == len(done)

    saved.budget_usd = 1.0
    summary = run_dialogues(config, dialogues, store, saved, metrics, sparc_root)
    recs = store.read_turns()
    assert len(recs) == sum(d.n_turns for d in dialogues)
    assert len({(r.dialogue_index, r.turn) for r in recs}) == len(recs)  # sin turnos repetidos
    assert client.calls == len(recs)  # no se repiten llamadas
    assert store.read_run().state == "completed"
    assert summary.qm.pct == 100.0
    assert store.read_run().spent_usd == pytest.approx(sum(c.cost_usd for r in recs for c in r.output.llm_calls))


def test_resume_rebuilds_predicted_history(tmp_path, dialogues, sparc_root):
    d = next(x for x in dialogues if x.n_turns >= 3)
    store = RunStore("h", tmp_path / "runs", tmp_path / "res")
    answers = {q: f"SELECT {i}" for i, q in enumerate(d.questions)}
    client = FakeClient(model="simulado", answers=answers)
    config = ConfigP(client=client)
    run = new_run(
        "h", config, client, {"path": "m", "sha256": "x"}, budget_usd=one_turn_budget(config, client, d, sparc_root)
    )
    with pytest.raises(RunStopped):
        run_dialogues(config, [d], store, run, OfficialMetrics(sparc_root), sparc_root)
    run = store.read_run()
    run.budget_usd = 1.0
    run_dialogues(config, [d], store, run, OfficialMetrics(sparc_root), sparc_root)
    recs = sorted(store.read_turns(), key=lambda r: r.turn)
    assert recs[-1].input["previous_predicted_sql"] == [f"SELECT {i}" for i in range(d.n_turns - 1)]
