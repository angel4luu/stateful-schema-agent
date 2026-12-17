"""Recalcular las métricas desde turns.jsonl reproduce resumen.json (T037: SC-005, US3-2)."""

import json

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.metrics.recompute import recompute
from schema_agent.runlog.store import RunStore


@pytest.fixture
def finished_run(tmp_path, sparc_root):
    dialogues = sample_dialogues(draw_sample("train", 20, 2026, sparc_root), sparc_root)
    # respuestas variadas: referencia en turnos impares, una consulta fija en los pares
    answers = {
        q: (g if i % 2 == 0 else "SELECT 1")
        for d in dialogues
        for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=False))
    }
    client = FakeClient(model="simulado", answers=answers)
    config = ConfigP(client=client)
    store = RunStore("rc", tmp_path / "runs", tmp_path / "res")
    run = new_run("rc", config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    run_dialogues(config, dialogues, store, run, OfficialMetrics(sparc_root), sparc_root)
    return store, client


def test_recompute_matches_recorded_summary(finished_run, sparc_root):
    store, client = finished_run
    calls = client.calls
    result = recompute(store, OfficialMetrics(sparc_root))
    assert result.differences == []
    assert client.calls == calls  # sin llamar al modelo
    assert 0 < result.summary.qm.pct < 100


def test_recompute_reports_tampered_summary(finished_run, sparc_root):
    store, _ = finished_run
    data = json.loads(store.summary_path.read_text())
    data["qm"]["correct"] += 1
    store.summary_path.write_text(json.dumps(data))
    result = recompute(store, OfficialMetrics(sparc_root))
    assert any(d.startswith("qm.correct") for d in result.differences)


def test_recompute_reports_tampered_turn_score(finished_run, sparc_root):
    store, _ = finished_run
    lines = store.turns_path.read_text().splitlines()
    rec = json.loads(lines[1])
    rec["qm"] = 1 - rec["qm"]
    lines[1] = json.dumps(rec)
    store.turns_path.write_text("\n".join(lines) + "\n")
    result = recompute(store, OfficialMetrics(sparc_root))
    assert any("turno" in d and "qm" in d for d in result.differences)
