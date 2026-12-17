"""Ejecuta `arnes run` con el modelo `simulado` sobre carpetas temporales (T057, T058)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ARTEFACTO = Path(__file__).resolve().parents[2]
SAMPLE = ARTEFACTO / "resultados" / "muestras" / "train_s2026_n20.json"
RUN_ID = "20261130-120000_P_train_s2026"


def cli_run(base: Path, key: str) -> tuple[Path, Path, str]:
    runs, res = base / "runs", base / "resultados"
    (res / "muestras").mkdir(parents=True)
    runs.mkdir()
    sample = res / "muestras" / SAMPLE.name
    shutil.copy(SAMPLE, sample)
    env = {**os.environ, "ARNES_RUNS_DIR": str(runs), "ARNES_RESULTADOS_DIR": str(res), "GEMINI_API_KEY": key}
    out = subprocess.run(
        [
            sys.executable,
            "-m",
            "schema_agent.cli",
            "run",
            "--config",
            "P",
            "--sample",
            str(sample),
            "--model",
            "simulado",
            "--budget-usd",
            "1",
            "--new-run-id",
            RUN_ID,
            "--yes",
        ],
        check=False,
        cwd=ARTEFACTO,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert out.returncode == 0, out.stderr
    return runs, res, out.stdout + out.stderr
