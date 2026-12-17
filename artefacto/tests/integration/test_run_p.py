"""Ejecución de P con el modelo simulado sobre la muestra (T023: US1-1 a US1-4)."""

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.store import RunStore


@pytest.fixture(scope="module")
def dialogues(sparc_root):
    return sample_dialogues(draw_sample("train", 20, 2026, sparc_root), sparc_root)


def _run(tmp_path, dialogues, sparc_root, client):
    store = RunStore("prueba", tmp_path / "runs", tmp_path / "resultados")
    config = ConfigP(client=client)
    run = new_run("prueba", config, client, {"path": "m.json", "sha256": "x"}, budget_usd=1.0)
    summary = run_dialogues(config, dialogues, store, run, OfficialMetrics(sparc_root), sparc_root)
    return store, summary


def test_run_p_with_gold_answers_gives_summary_by_turn_group(tmp_path, dialogues, sparc_root):
    client = FakeClient.with_gold(dialogues)
    store, s = _run(tmp_path, dialogues, sparc_root, client)
    n = sum(d.n_turns for d in dialogues)
    assert s.qm.total == s.ex.total == n and s.im.total == 20
    assert s.qm.pct == s.ex.pct == s.im.pct == 100.0
    assert set(s.by_turn_group) == {"1", "2", "3", "4", ">4"}
    assert sum(g["n_turns"] for g in s.by_turn_group.values()) == n
    assert store.read_run().state == "completed"
    assert store.summary_path.exists()
    assert len(store.read_turns()) == n
    assert s.limitations and "contaminación" in s.limitations[0]


def test_history_is_predicted_sql_never_gold(tmp_path, dialogues, sparc_root):
    """Predicciones distintas de la referencia: el historial registrado debe ser el predicho."""
    answers = {q: f"SELECT {i} -- pred" for i, q in enumerate(q for d in dialogues for q in d.questions)}
    client = FakeClient(model="simulado", answers=answers)
    store, s = _run(tmp_path, dialogues, sparc_root, client)
    recs = store.read_turns()
    by_dialogue = {}
    for r in recs:
        by_dialogue.setdefault(r.dialogue_index, []).append(r)
    gold = {d.index: d.gold_sql for d in dialogues}
    checked = 0
    for idx, rs in by_dialogue.items():
        rs.sort(key=lambda r: r.turn)
        for r in rs:
            prev = r.input["previous_predicted_sql"]
            assert prev == [x.output.sql for x in rs[: r.turn - 1]]
            assert not set(prev) & set(gold[idx])
            assert "schema_ddl" not in r.input and len(r.input["schema_sha256"]) == 64
            checked += r.turn > 1
    assert checked > 0
    assert s.qm.correct == 0


def test_non_executable_sql_counts_as_wrong_and_dialogue_continues(tmp_path, dialogues, sparc_root):
    d = dialogues[0]
    answers = {q: g for q, g in zip(d.questions, d.gold_sql, strict=False)}
    answers[d.questions[0]] = "SELECT no_such_column FROM no_such_table"
    client = FakeClient(model="simulado", answers=answers)
    store, s = _run(tmp_path, [d], sparc_root, client)
    recs = sorted(store.read_turns(), key=lambda r: r.turn)
    assert len(recs) == d.n_turns
    assert recs[0].ex == 0 and not recs[0].execution.ok and recs[0].execution.error
    assert recs[1].input["previous_predicted_sql"][0] == "SELECT no_such_column FROM no_such_table"
    assert s.counts["exec_errors"] == 1
    assert s.im.correct == 0


def test_empty_sql_is_recorded_and_dialogue_continues(tmp_path, dialogues, sparc_root):
    d = dialogues[0]
    client = FakeClient(model="simulado", fixed_sql="")
    store, s = _run(tmp_path, [d], sparc_root, client)
    recs = store.read_turns()
    assert len(recs) == d.n_turns and all(r.status == "empty_sql" for r in recs)
    assert s.counts["empty_sql"] == d.n_turns
