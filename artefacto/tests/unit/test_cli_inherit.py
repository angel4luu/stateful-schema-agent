"""The two read-only inheritance analysis commands use only stored runs."""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from schema_agent.data.sparc import sha256_file
from schema_agent.runlog.store import RunStore

from .test_inherit_report import pairs

ARTEFACTO = Path(__file__).resolve().parents[2]


def invoke(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "schema_agent.cli", *args],
        cwd=ARTEFACTO,
        env={**os.environ, "ARNES_RUNS_DIR": str(tmp_path / "runs"), "GEMINI_API_KEY": ""},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def saved_pair(tmp_path: Path) -> tuple[str, str]:
    """Las ejecuciones guardan la huella del tables.json de una raíz de juguete (la raíz se compara por huella)."""
    root = tmp_path / "raiz"
    root.mkdir(exist_ok=True)
    (root / "tables.json").write_text("[]", encoding="utf-8")
    data = {"level": "n100", "root": "/otra/carpeta/n100", "tables_sha256": sha256_file(root / "tables.json")}
    base, module = pairs()[0]
    for item in (base, module):
        store = RunStore(item.run.run_id, tmp_path / "runs")
        store.write_run(replace(item.run, data=data))
        for rec in item.records:
            store.append_turn(rec)
    return base.run.run_id, module.run.run_id


def test_report_and_power_cli_write_files_without_model(tmp_path: Path) -> None:
    base, module = saved_pair(tmp_path)
    out = tmp_path / "output"
    report = invoke(
        tmp_path, "inherit-report", "--pair", base, module, "--data-root", str(tmp_path / "raiz"), "--out", str(out)
    )
    assert report.returncode == 0, report.stderr
    assert (out / "informe.json").exists()
    assert (out / "informe.md").exists()
    assert json.loads((out / "informe.json").read_text())["selected_variant"]["variant"] == "V1"
    power_file = tmp_path / "potencia.json"
    power = invoke(tmp_path, "inherit-power", "--pair", base, module, "--capacity", "1018", "--out", str(power_file))
    assert power.returncode == 0, power.stderr
    assert json.loads(power_file.read_text())["target_pp"] == 2.0


def test_pairing_error_is_nonzero(tmp_path: Path) -> None:
    base, module = saved_pair(tmp_path)
    store = RunStore(module, tmp_path / "runs")
    store.write_run(replace(store.read_run(), sample={"path": "different", "sha256": "different"}))
    result = invoke(tmp_path, "inherit-report", "--pair", base, module, "--out", str(tmp_path / "bad"))
    assert result.returncode != 0
    assert "error" in result.stderr
