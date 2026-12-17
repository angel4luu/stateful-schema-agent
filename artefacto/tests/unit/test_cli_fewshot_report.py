"""Read-only fewshot report and power CLI smoke tests with synthetic stored runs."""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from schema_agent.data.sparc import sha256_file
from schema_agent.runlog.store import RunStore

from .test_fewshot_report import pair

ROOT = Path(__file__).resolve().parents[2]


def invoke(tmp_path, *args):
    return subprocess.run(
        [sys.executable, "-m", "schema_agent.cli", *args],
        cwd=ROOT,
        env={**os.environ, "ARNES_RUNS_DIR": str(tmp_path / "runs"), "GEMINI_API_KEY": ""},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def stored(tmp_path):
    root = tmp_path / "raiz"
    root.mkdir()
    (root / "tables.json").write_text("[]")
    data = {"level": "n100", "root": "/private/root", "tables_sha256": sha256_file(root / "tables.json")}
    base, module = pair()
    for item in (base, module):
        store = RunStore(item.run.run_id, tmp_path / "runs")
        store.write_run(replace(item.run, data=data))
        for r in item.records:
            store.append_turn(r)
    return root, base.run.run_id, module.run.run_id


def test_commands_write_synthetic_report(tmp_path):
    root, base, module = stored(tmp_path)
    out = tmp_path / "output"
    result = invoke(tmp_path, "fewshot-report", "--pair", base, module, "--data-root", str(root), "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert (out / "informe.md").exists()
    assert json.loads((out / "informe.json").read_text())["selected_variant"]["variant"] == "V1"
    power = tmp_path / "potencia.json"
    result = invoke(tmp_path, "fewshot-power", "--pair", base, module, "--capacity", "1018", "--out", str(power))
    assert result.returncode == 0, result.stderr
    assert json.loads(power.read_text())["target_pp"] == 2


def test_bad_pair_is_nonzero(tmp_path):
    _, base, module = stored(tmp_path)
    store = RunStore(module, tmp_path / "runs")
    store.write_run(replace(store.read_run(), model="other"))
    result = invoke(tmp_path, "fewshot-report", "--pair", base, module, "--out", str(tmp_path / "bad"))
    assert result.returncode != 0
    assert "error" in result.stderr
