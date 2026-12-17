"""`arnes factorial` (004, T022; contracts/cli.md, FR-012, SC-003, SC-004): informe 2 × 2 desde los registros."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schema_agent import cli
from schema_agent.configs.base import get_config
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.store import RunStore

CONFIGS = ("A0", "C-min", "A-min", "A-min-estado")


@pytest.fixture(scope="module")
def runs_dir(tmp_path_factory, sparc_root) -> Path:
    """Cuatro ejecuciones simuladas sobre la misma muestra; algunos turnos con SQL roto para que haya correcciones."""
    root = tmp_path_factory.mktemp("factorial")
    dialogues = sample_dialogues(draw_sample("train", 4, 2026, sparc_root), sparc_root)
    answers = {
        q: (g if i % 2 == 0 else "SELECT nada FROM ninguna")
        for d in dialogues
        for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=True))
    }
    for name in CONFIGS:
        client = FakeClient(model="simulado", answers=answers)
        config = get_config(name, client=client)
        store = RunStore(name, root / "runs", root / "res")
        run = new_run(name, config, client, {"path": "train_s2026_n4.json", "sha256": "x"}, 1.0)
        store.write_run(run)
        run_dialogues(config, dialogues, store, run, OfficialMetrics(sparc_root), sparc_root)
    return root / "runs"


def factorial(runs_dir: Path, out: Path, ids: tuple[str, ...] = CONFIGS) -> int:
    return cli.main(["factorial", "--runs", *ids, "--runs-dir", str(runs_dir), "--out", str(out)])


def test_report_fields(runs_dir, tmp_path):
    assert factorial(runs_dir, tmp_path / "a") == 0
    report = json.loads((tmp_path / "a" / "informe.json").read_text(encoding="utf-8"))
    assert report["runs"] == {name: name for name in CONFIGS}
    assert set(report["metrics"]) == set(CONFIGS)
    for m in report["metrics"].values():
        assert {"ex_t2_pct", "qm_t2_pct", "im_pct", "ex_by_group_pct", "cost_per_turn_usd", "calls_per_turn"} <= set(m)
    assert set(report["effects"]) == {"agent", "state_in_agent", "state_single_call", "interaction"}
    for e in report["effects"].values():
        assert {"diff_pp", "low_pp", "high_pp", "n_dialogues"} <= set(e)
    assert set(report["corrections"]) == {"A-min", "A-min-estado"}
    assert report["corrections"]["A-min"]["corrected_turns"] > 0
    assert set(report["after_previous"]) == set(CONFIGS)
    assert "pct" in report["g1b"]
    assert report["provenance"]["pct"] == 100.0
    assert set(report["rescue"]) >= {"activate", "effect_pp", "low_pp", "thresholds"}
    assert (tmp_path / "a" / "informe.md").exists()


def test_report_is_reproducible(runs_dir, tmp_path):
    assert factorial(runs_dir, tmp_path / "a") == 0
    assert factorial(runs_dir, tmp_path / "b") == 0
    a = (tmp_path / "a" / "informe.json").read_text(encoding="utf-8")
    b = (tmp_path / "b" / "informe.json").read_text(encoding="utf-8")
    assert a == b


def test_wrong_order_is_rejected(runs_dir, tmp_path):
    assert factorial(runs_dir, tmp_path / "x", ("C-min", "A0", "A-min", "A-min-estado")) == 2


def test_other_sample_or_model_is_rejected(runs_dir, tmp_path):
    import shutil

    for field, value in (("sample", {"path": "otra.json", "sha256": "y"}), ("model", "otro-modelo")):
        copy = tmp_path / f"runs-{field}"
        shutil.copytree(runs_dir, copy)
        path = copy / "A-min" / "run.json"
        run = json.loads(path.read_text(encoding="utf-8"))
        run[field] = value
        path.write_text(json.dumps(run), encoding="utf-8")
        assert factorial(copy, tmp_path / f"out-{field}") == 2


def test_other_state_params_are_rejected(runs_dir, tmp_path):
    # Revisión T028: la procedencia se reconstruye con θ de config/estado.toml; las ejecuciones deben usarlo.
    import shutil

    copy = tmp_path / "runs-params"
    shutil.copytree(runs_dir, copy)
    for name in ("C-min", "A-min-estado"):
        path = copy / name / "run.json"
        run = json.loads(path.read_text(encoding="utf-8"))
        run["params_sha256"] = "otro"
        path.write_text(json.dumps(run), encoding="utf-8")
    assert factorial(copy, tmp_path / "out") == 2


def test_turn_without_subschema_is_an_error_not_a_crash(runs_dir, tmp_path):
    # Revisión T028: un turno sin «restricted» (p. ej., desbordamiento) no rompe la orden con una traza.
    import shutil

    copy = tmp_path / "runs-turns"
    shutil.copytree(runs_dir, copy)
    path = copy / "A-min-estado" / "turns.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["output"]["details"] = {}
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert factorial(copy, tmp_path / "out") == 2
