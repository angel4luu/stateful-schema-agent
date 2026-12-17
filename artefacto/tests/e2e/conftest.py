"""Interfaz real (`arnes ui`) sobre carpetas temporales, para las pruebas de Playwright (T042–T044).

Cada módulo de pruebas arranca su propio servidor con `ARNES_RUNS_DIR` y `ARNES_RESULTADOS_DIR` apuntando a una
carpeta temporal: nunca se tocan `runs/` ni `resultados/` del artefacto. Solo se usa el modelo `simulado` (sin red);
la clave es un valor ficticio, necesario para que la interfaz habilite el lanzamiento.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import read_sample, sample_dialogues
from schema_agent.data.sparc import sha256_file
from schema_agent.harness.runner import RunStopped, new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.store import RunStore

ARTEFACTO = Path(__file__).resolve().parents[2]
SAMPLE_NAME = "train_s2026_n20.json"
SAMPLE = ARTEFACTO / "resultados" / "muestras" / SAMPLE_NAME
FAKE_KEY = "clave-ficticia-e2e-0000"
COMPLETED = "20261130-090000_P_train_s2026"
STOPPED = "20261130-100000_P_train_s2026"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_dirs(base: Path) -> tuple[Path, Path]:
    runs, res = base / "runs", base / "resultados"
    (res / "muestras").mkdir(parents=True)
    runs.mkdir()
    shutil.copy(SAMPLE, res / "muestras" / SAMPLE_NAME)
    return runs, res


def _freeze(store: RunStore, started: str) -> None:
    """Fechas fijas para que las capturas no cambien de un día a otro; estimación como la de `arnes estimate`."""
    run = store.read_run()
    run.started_at = run.updated_at = started
    run.estimated_cost_usd, run.estimated_cost_upper_usd = 0.003328, 0.029427
    store.write_run(run)


def seed_runs(runs: Path, res: Path, sparc_root: Path) -> list:
    """Una ejecución completada con aciertos mixtos y otra detenida por límite, con ids y fechas fijos."""
    sample = read_sample(res / "muestras" / SAMPLE_NAME)
    dialogues = sample_dialogues(sample, sparc_root)
    answers = {}
    for d in dialogues:
        for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=False)):
            wrong = i >= 1 and (d.index + i) % 3 == 0
            answers[q] = "SELECT count(*) FROM sqlite_master" if wrong else g
    meta = {"path": SAMPLE_NAME, "sha256": sha256_file(res / "muestras" / SAMPLE_NAME)}
    metrics = OfficialMetrics(sparc_root)

    client = FakeClient(model="simulado", answers=answers)
    config = ConfigP(client=client)
    done = RunStore(COMPLETED, runs, res)
    run_dialogues(config, dialogues, done, new_run(COMPLETED, config, client, meta, 1.0), metrics, sparc_root)
    _freeze(done, "2026-11-30T09:00:00-05:00")

    client2 = FakeClient(model="simulado", answers=answers)
    config2 = ConfigP(client=client2)
    stopped = RunStore(STOPPED, runs, res)
    with pytest.raises(RunStopped):
        run_dialogues(
            config2, dialogues, stopped, new_run(STOPPED, config2, client2, meta, 0.0012), metrics, sparc_root
        )
    _freeze(stopped, "2026-11-30T10:00:00-05:00")
    return dialogues


@contextmanager
def serve(runs: Path, res: Path, latency_s: float = 0.0):
    port = _free_port()
    env = {
        **os.environ,
        "ARNES_RUNS_DIR": str(runs),
        "ARNES_RESULTADOS_DIR": str(res),
        "GEMINI_API_KEY": FAKE_KEY,
        "ARNES_SIMULADO_LATENCIA_S": str(latency_s),
    }
    log = open(runs.parent / "ui.log", "wb")  # noqa: SIM115
    proc = subprocess.Popen(
        [sys.executable, "-m", "schema_agent.cli", "ui", "--port", str(port)],
        cwd=ARTEFACTO,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "/_componentes", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError((runs.parent / "ui.log").read_text())
        yield url
    finally:
        proc.terminate()
        proc.wait(10)
        log.close()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def seeded(tmp_path_factory, sparc_root):
    """Servidor con las dos ejecuciones de ejemplo (revisión y capturas)."""
    runs, res = make_dirs(tmp_path_factory.mktemp("ui"))
    # el código oficial usa asyncio.run; Playwright ya tiene un bucle en este hilo
    with ThreadPoolExecutor(1) as pool:
        dialogues = pool.submit(seed_runs, runs, res, sparc_root).result()
    with serve(runs, res) as url:
        yield {"url": url, "runs": runs, "res": res, "dialogues": dialogues}


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1280, "height": 900}, "locale": "es-CO"}
