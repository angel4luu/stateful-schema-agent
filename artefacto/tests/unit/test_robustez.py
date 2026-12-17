"""Correcciones de la revisión de código de T063: registro, bloqueo, reanudación, errores y origen de la interfaz."""

import os
import sqlite3

import pytest
from fastapi.testclient import TestClient

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.harness.runner import RunStopped, allocate_run_id, new_run, resume_mismatches, run_dialogues
from schema_agent.harness.sql_exec import execute
from schema_agent.llm.client import RetriesExhausted, TransientError
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.lock import LockBusy, acquire, read_lock, write_lock
from schema_agent.runlog.store import RunStore
from schema_agent.ui.app import UISettings, create_app


@pytest.fixture(scope="module")
def dialogues(sparc_root):
    return sample_dialogues(draw_sample("train", 2, 2026, sparc_root), sparc_root)


def _run(tmp_path, dialogues, sparc_root, client=None, run_id="r"):
    store = RunStore(run_id, tmp_path / "runs", tmp_path / "res")
    client = client or FakeClient.with_gold(dialogues)
    config = ConfigP(client=client)
    run = new_run(run_id, config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    store.write_run(run)
    return store, client, config, run


def test_partial_last_line_is_dropped_before_appending(tmp_path, dialogues, sparc_root):
    store, _, config, run = _run(tmp_path, dialogues, sparc_root)
    run_dialogues(config, dialogues, store, run, OfficialMetrics(sparc_root), sparc_root)
    records = store.read_turns()
    lines = store.turns_path.read_text(encoding="utf-8").splitlines(keepends=True)
    # proceso terminado a mitad de escribir el último turno: queda una línea sin salto final
    store.turns_path.write_text("".join(lines[:-1]) + lines[-1][:40], encoding="utf-8")
    assert len(store.read_turns()) == len(records) - 1 == store.count_turns()
    store.append_turn(records[-1])
    assert [(r.dialogue_index, r.turn) for r in store.read_turns()] == [(r.dialogue_index, r.turn) for r in records]
    assert store.count_turns() == len(records)


def test_live_lock_of_another_process_on_the_same_run_is_not_taken(tmp_path):
    runs = tmp_path / "runs"
    other = 1  # PID 1 siempre está vivo y no es este proceso ni su padre
    write_lock("x", other, runs)
    with pytest.raises(LockBusy):
        acquire("x", runs)
    write_lock("x", os.getppid(), runs)  # la interfaz que lanzó este proceso
    assert acquire("x", runs).pid == os.getpid()


def test_lock_is_created_exclusively(tmp_path):
    runs = tmp_path / "runs"
    acquire("a", runs)
    assert read_lock(runs).run_id == "a"
    with pytest.raises(LockBusy):
        acquire("b", runs)


def test_allocate_run_id_reserves_the_directory(tmp_path):
    a = allocate_run_id("P", "train", 2026, tmp_path)
    b = allocate_run_id("P", "train", 2026, tmp_path)
    assert a != b and (tmp_path / a).is_dir() and (tmp_path / b).is_dir()


def test_resume_refuses_another_prompt_sample_or_decoding(tmp_path, dialogues, sparc_root):
    _, client, config, run = _run(tmp_path, dialogues, sparc_root)
    run.sample["sha256"] = "abc"
    assert resume_mismatches(run, config, client, "abc") == []
    assert resume_mismatches(run, config, client, "otra")[0].startswith("huella de la muestra")
    run.prompt_sha256 = "v1"
    assert any(m.startswith("huella del prompt") for m in resume_mismatches(run, config, client, "abc"))
    client.decoding["max_output_tokens"] = 1
    assert any(m.startswith("decodificación") for m in resume_mismatches(run, config, client, "abc"))


def test_transient_error_while_counting_tokens_is_retried():
    class Flaky(FakeClient):
        fails = 2

        def count_tokens(self, prompt):
            if self.fails:
                self.fails -= 1
                raise TransientError("503 simulado")
            return super().count_tokens(prompt)

    waits = []
    _, call = Flaky(model="simulado", sleep=waits.append).generate("hola")
    assert len(call.retries) == 2 == len(waits)
    always = Flaky(model="simulado", sleep=lambda s: None)
    always.fails = 99
    with pytest.raises(RetriesExhausted):
        always.generate("hola")


def test_unexpected_error_stops_the_run_as_resumable(tmp_path, dialogues, sparc_root):
    class Broken(FakeClient):
        def _call(self, prompt):
            raise ValueError("400 simulado")

    store, _, config, run = _run(tmp_path, dialogues, sparc_root, client=Broken.with_gold(dialogues))
    with pytest.raises(RunStopped) as e:
        run_dialogues(config, dialogues, store, run, OfficialMetrics(sparc_root), sparc_root)
    assert e.value.state == "stopped_error" and "ValueError" in e.value.reason
    assert store.read_run().state == "stopped_error"


def test_blob_results_are_recorded_as_hex(tmp_path):
    db = tmp_path / "b.sqlite"
    sqlite3.connect(db).close()
    ex = execute(db, "SELECT x'00ff', 'texto', 1")
    assert ex.ok and ex.rows == [["x'00ff'", "texto", 1]]


@pytest.fixture
def ui(tmp_path):
    launched = []
    app = create_app(
        UISettings(
            runs_dir=tmp_path / "runs",
            resultados_dir=tmp_path / "res",
            has_key=lambda: True,
            launcher=lambda a, p: launched.append(a) or os.getpid(),
        )
    )
    return app, launched


def test_post_from_another_origin_is_rejected(ui):
    app, launched = ui
    c = TestClient(app, base_url="http://127.0.0.1:8000")
    data = {"config": "P", "sample": "m.json", "model": "simulado", "budget": "50", "confirm": "on"}
    r = c.post("/runs", data=data, headers={"Origin": "https://ataque.example"})
    assert r.status_code == 403 and launched == []
    assert c.post("/runs", data=data, headers={"Origin": "http://127.0.0.1:8000"}).status_code != 403


def test_non_local_host_is_rejected(ui):
    app, _ = ui
    assert TestClient(app, base_url="http://ataque.example:8000").get("/").status_code == 403
    assert TestClient(app, base_url="http://localhost:8000").get("/").status_code == 200
