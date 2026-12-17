"""T007 (005, R2): `--level` y `--data-root` en `run`, `estimate` y `check-gold`; `run.json` guarda la raíz y su
huella, y reanudar con otra raíz es un error."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from schema_agent.data.sparc import sha256_file
from schema_agent.harness.runner import data_record, resume_mismatches
from schema_agent.models import Run

ARTEFACTO = Path(__file__).resolve().parents[2]
SAMPLE = ARTEFACTO / "resultados" / "muestras" / "train_s2026_n20.json"
RUN_ID = "20261202-120000_P_train_s2026"


def mirror(sparc: Path, dest: Path) -> Path:
    """Raíz equivalente a la copia de SParC (enlaces), para probar `--data-root` sin ampliar."""
    dest.mkdir(parents=True)
    for name in ("train.json", "dev.json", "tables.json", "database"):
        (dest / name).symlink_to(sparc / name)
    return dest


def arnes(base: Path, *args: str) -> subprocess.CompletedProcess[str]:
    runs, res = base / "runs", base / "resultados"
    (res / "muestras").mkdir(parents=True, exist_ok=True)
    runs.mkdir(exist_ok=True)
    env = {**os.environ, "ARNES_RUNS_DIR": str(runs), "ARNES_RESULTADOS_DIR": str(res), "GEMINI_API_KEY": "x"}
    return subprocess.run(
        [sys.executable, "-m", "schema_agent.cli", *args],
        check=False,
        cwd=ARTEFACTO,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


@pytest.fixture(scope="module")
def produced(tmp_path_factory, sparc_root):
    base = tmp_path_factory.mktemp("nivel")
    root = mirror(sparc_root, base / "raiz")
    sample = base / "resultados" / "muestras" / SAMPLE.name
    sample.parent.mkdir(parents=True)
    shutil.copy(SAMPLE, sample)
    args = ["--config", "P", "--sample", str(sample), "--model", "simulado", "--data-root", str(root)]
    out = arnes(base, "run", *args, "--budget-usd", "1", "--new-run-id", RUN_ID, "--yes")
    assert out.returncode == 0, out.stderr
    run = json.loads((base / "runs" / RUN_ID / "run.json").read_text())
    return base, root, sample, run


def test_run_json_records_root(produced):
    _, root, _, run = produced
    assert run["data"]["level"] == ""
    assert run["data"]["root"] == str(root)
    assert run["data"]["tables_sha256"] == sha256_file(root / "tables.json")


def test_turns_record_schema_size(produced):
    base, _, _, _ = produced
    turns = [json.loads(x) for x in (base / "runs" / RUN_ID / "turns.jsonl").read_text().splitlines()]
    sizes = [t["output"]["details"]["schema_size"] for t in turns]
    assert all(s["tables"] > 0 and s["columns"] >= s["tables"] for s in sizes)


def test_level_and_data_root_are_exclusive(produced):
    base, root, sample, _ = produced
    out = arnes(
        base, "estimate", "--config", "P", "--sample", str(sample), "--model", "simulado",
        "--level", "n100", "--data-root", str(root),
    )  # fmt: skip
    assert out.returncode == 2


def test_check_gold_accepts_data_root(produced):
    base, root, sample, _ = produced
    out = arnes(base, "check-gold", "--sample", str(sample), "--data-root", str(root))
    assert out.returncode == 0, out.stderr


def test_resume_with_other_root_is_mismatch(produced, tmp_path):
    from fixtures.scripted import ScriptedClient
    from schema_agent.configs.p import ConfigP

    _, root, sample, run_json = produced
    run = Run.from_dict(run_json)
    client = ScriptedClient(model="simulado")
    config = ConfigP(client=client)
    other = data_record(None, tmp_path / "otra")
    found = resume_mismatches(run, config, client, sha256_file(sample), {}, other)
    assert any(m.startswith("raíz de datos") for m in found)
    same = data_record(None, root)
    assert not any(
        m.startswith("raíz de datos") for m in resume_mismatches(run, config, client, run.sample["sha256"], {}, same)
    )


def test_dialogues_come_from_data_root(produced, tmp_path, sparc_root):
    """R21: con `--data-root`, la muestra y sus diálogos se leen de esa raíz (CoSQL tiene su propio train.json)."""
    base, _, sample, _ = produced
    root = tmp_path / "otra"
    root.mkdir()
    for name in ("dev.json", "tables.json", "database"):
        (root / name).symlink_to(sparc_root / name)
    (root / "train.json").write_text((sparc_root / "train.json").read_text(encoding="utf-8") + "\n", encoding="utf-8")
    data = json.loads(sample.read_text())
    data["source_sha256"] = sha256_file(root / "train.json")
    own = tmp_path / "muestra_otra.json"
    own.write_text(json.dumps(data))
    out = arnes(base, "check-gold", "--sample", str(own), "--data-root", str(root))
    assert out.returncode == 0, out.stderr
    out = arnes(
        base, "estimate", "--config", "P", "--sample", str(own), "--model", "simulado", "--data-root", str(root)
    )
    assert out.returncode == 0, out.stderr
