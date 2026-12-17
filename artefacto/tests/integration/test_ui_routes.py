"""Rutas de la interfaz con fastapi.testclient (T041: contracts/ui.md, FR-020)."""

import os

import pytest
from fastapi.testclient import TestClient

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues, write_sample
from schema_agent.harness.runner import RunStopped, new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.lock import read_lock, write_lock
from schema_agent.runlog.store import RunStore
from schema_agent.ui.app import UISettings, create_app

SECRET = "clave-secreta-de-prueba-123"


@pytest.fixture
def dirs(tmp_path, sparc_root):
    runs, res = tmp_path / "runs", tmp_path / "resultados"
    sample = draw_sample("train", 3, 2026, sparc_root)
    write_sample(sample, res / "muestras" / "train_s2026_n3.json")
    dialogues = sample_dialogues(sample, sparc_root)
    answers = {
        q: (g if i % 2 == 0 else "SELECT nada FROM ninguna")
        for d in dialogues
        for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=False))
    }
    # una ejecución completada
    client = FakeClient(model="simulado", answers=answers)
    config = ConfigP(client=client)
    done = RunStore("completada", runs, res)
    run_dialogues(
        config,
        dialogues,
        done,
        new_run("completada", config, client, {"path": "train_s2026_n3.json", "sha256": "x"}, 1.0),
        OfficialMetrics(sparc_root),
        sparc_root,
    )
    # una ejecución detenida por límite
    client2 = FakeClient(model="simulado", answers=answers)
    config2 = ConfigP(client=client2)
    stopped = RunStore("detenida", runs, res)
    run = new_run(
        "detenida",
        config2,
        client2,
        {"path": "train_s2026_n3.json", "sha256": "x"},
        client2.max_call_cost_usd(300) * 1.5,
    )
    with pytest.raises(RunStopped):
        run_dialogues(config2, dialogues, stopped, run, OfficialMetrics(sparc_root), sparc_root)
    return runs, res, dialogues


def make_client(dirs, has_key=True, launched=None):
    runs, res, _ = dirs

    def launcher(args, log_path):
        if launched is not None:
            launched.append(args)
        return os.getpid()  # un proceso vivo hace de ejecución lanzada

    return TestClient(
        create_app(
            UISettings(runs_dir=runs, resultados_dir=res, has_key=lambda: has_key, launcher=launcher, launch_wait_s=0)
        ),
        base_url="http://127.0.0.1",
    )


def test_screens_return_200(dirs):
    c = make_client(dirs)
    d0 = dirs[2][0]
    for url in [
        "/",
        "/?config=P",
        "/runs/completada",
        "/runs/detenida",
        f"/runs/completada/dialogues/{d0.index}",
        "/new",
        "/new?config=P",
        "/_componentes",
    ]:
        r = c.get(url)
        assert r.status_code == 200, url
    page = c.get("/").text
    assert "completada" in page and "detenida" in page
    assert "Detenida por límite de coste" in c.get("/runs/detenida").text
    detail = c.get("/runs/completada").text
    assert "IM · principal" in detail and "<svg" in detail and "Reanudar" not in detail
    dlg = c.get(f"/runs/completada/dialogues/{d0.index}").text
    assert d0.questions[0] in dlg and "SQL de referencia" in dlg


def test_tabs_filter_and_disabled_configs(dirs):
    c = make_client(dirs)
    page = c.get("/?config=P").text
    assert 'title="Disponible en el sprint S6"' in page  # R aún no construida
    assert "Sin ejecuciones de la configuración A" in c.get("/?config=A").text
    partial = c.get("/?config=P", headers={"HX-Request": "true", "HX-Target": "ar-runs"}).text
    assert partial.lstrip().startswith('<div class="ar-rows"') and "<html" not in partial


def test_404_for_unknown_run_or_dialogue(dirs):
    c = make_client(dirs)
    assert c.get("/runs/no-existe").status_code == 404
    assert c.get("/runs/completada/dialogues/999999").status_code == 404
    assert c.get("/runs/no-existe/progress").status_code == 404


def test_without_key_launch_is_disabled_with_notice(dirs):
    c = make_client(dirs, has_key=False)
    page = c.get("/").text
    assert "GEMINI_API_KEY" in page
    assert '<button class="ar-btn" type="submit" disabled' in page  # «Nueva ejecución» desactivada
    r = c.post(
        "/runs",
        data={"config": "P", "sample": "train_s2026_n3.json", "model": "simulado", "budget": "0.01", "confirm": "on"},
    )
    assert r.status_code == 422 and "GEMINI_API_KEY" in r.text


def test_launch_requires_budget_and_confirmation(dirs):
    launched = []
    c = make_client(dirs, launched=launched)
    base = {"config": "P", "sample": "train_s2026_n3.json", "model": "simulado"}
    r = c.post("/runs", data={**base, "budget": "", "confirm": "on"})
    assert r.status_code == 422 and "obligatorio" in r.text
    r = c.post("/runs", data={**base, "budget": "0.01"})
    assert r.status_code == 422 and "confirmación" in r.text
    assert launched == []


def test_launch_spawns_run_and_creates_lock_then_409(dirs):
    launched = []
    c = make_client(dirs, launched=launched)
    r = c.post(
        "/runs",
        data={"config": "P", "sample": "train_s2026_n3.json", "model": "simulado", "budget": "0.01", "confirm": "on"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    run_id = r.headers["location"].rsplit("/", 1)[1]
    args = launched[0]
    assert args[0] == "run" and "--yes" in args and args[args.index("--new-run-id") + 1] == run_id
    assert args[args.index("--budget-usd") + 1] == "0.01"
    assert read_lock(dirs[0]).run_id == run_id
    r = c.post(
        "/runs",
        data={"config": "P", "sample": "train_s2026_n3.json", "model": "simulado", "budget": "0.01", "confirm": "on"},
    )
    assert r.status_code == 409 and f"/runs/{run_id}" in r.text
    assert len(launched) == 1
    assert "disabled" in c.get("/").text.split("Nueva ejecución")[0] or "Ejecución en curso" in c.get("/").text


def test_resume_stopped_run_with_higher_limit(dirs):
    launched = []
    c = make_client(dirs, launched=launched)
    r = c.post("/runs/detenida/resume", data={"budget": "0.0000001"})
    assert r.status_code == 422
    r = c.post("/runs/detenida/resume", data={"budget": "1"}, follow_redirects=False)
    assert r.status_code == 303 and launched[0][launched[0].index("--run-id") + 1] == "detenida"
    assert c.post("/runs/completada/resume", data={"budget": "1"}).status_code == 409  # ya hay una en curso


def test_progress_partial_polls_while_running_and_refreshes_at_end(dirs):
    runs, res, _ = dirs
    c = make_client(dirs)
    store = RunStore("detenida", runs, res)
    run = store.read_run()
    run.transition("running")
    store.write_run(run)
    write_lock("detenida", os.getpid(), runs)
    r = c.get("/runs/detenida/progress")
    assert r.status_code == 200 and 'hx-trigger="every 2s"' in r.text and "HX-Refresh" not in r.headers
    r = c.get("/runs/completada/progress")
    assert r.headers.get("HX-Refresh") == "true" and "every 2s" not in r.text


def test_abandoned_lock_marks_run_interrupted(dirs):
    runs, res, _ = dirs
    store = RunStore("detenida", runs, res)
    run = store.read_run()
    run.transition("running")
    store.write_run(run)
    write_lock("detenida", 999_999_9, runs)  # PID inexistente
    c = make_client(dirs)
    assert "Interrumpida" in c.get("/runs/detenida").text
    assert read_lock(runs) is None


def test_no_response_contains_the_key(dirs, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", SECRET)
    runs, res, d = dirs
    c = TestClient(
        create_app(UISettings(runs_dir=runs, resultados_dir=res, launcher=lambda a, p: os.getpid(), launch_wait_s=0))
    )
    pages = [
        c.get(u)
        for u in [
            "/",
            "/runs/completada",
            f"/runs/completada/dialogues/{d[0].index}",
            "/new",
            "/_componentes",
            "/runs/completada/progress",
            "/runs/x",
        ]
    ]
    pages.append(
        c.post(
            "/estimate",
            data={
                "config": "P",
                "sample": "train_s2026_n3.json",
                "model": "simulado",
                "budget": "0.01",
                "confirm": "on",
            },
        )
    )
    pages.append(c.post("/runs", data={"config": "P", "sample": "nope", "model": "simulado"}))
    assert "GEMINI_API_KEY" not in pages[0].text  # con clave no hay aviso
    for r in pages:
        assert SECRET not in r.text
        assert all(SECRET not in v for v in r.headers.values())


def test_dialogue_shows_state_block_and_subschema_from_details(dirs, sparc_root):
    """T031: bajo cada turno, el bloque de estado y las tablas del subesquema de `details` (solo si existen)."""
    from functools import partial

    from schema_agent.configs.base import get_config
    from schema_agent.data.schema import get_schema

    runs, res, dialogues = dirs
    d = next(x for x in dialogues if x.n_turns >= 2)
    client = FakeClient(model="simulado", answers={q: g for q, g in zip(d.questions, d.gold_sql, strict=True)})
    config = get_config("C-min", client=client, schema_of=partial(get_schema, root=sparc_root))
    store = RunStore("cmin", runs, res)
    meta = {"path": "train_s2026_n3.json", "sha256": "x"}
    run_dialogues(
        config, [d], store, new_run("cmin", config, client, meta, 1.0), OfficialMetrics(sparc_root), sparc_root
    )
    rec2 = next(r for r in store.read_turns() if r.turn == 2)

    page = make_client(dirs).get(f"/runs/cmin/dialogues/{d.index}").text
    assert "Contexto del turno" in page
    assert "Schema elements used earlier in this conversation:" in page  # bloque de estado del turno 2
    assert "Subesquema" in page
    for table in rec2.output.details["restricted"]["tables"]:
        assert table in page
    assert "esquema completo" in page  # turno 1: estado vacío → esquema completo

    p_page = make_client(dirs).get(f"/runs/completada/dialogues/{dialogues[0].index}").text
    assert "Contexto del turno" not in p_page  # P no registra details: la pantalla de S1 no cambia


def test_dialogue_shows_agentic_correction_from_details(dirs, sparc_root):
    """004/T015: bajo un turno de A-min, el motivo de la corrección, el mensaje, el primer SQL y la regla aplicada."""
    from schema_agent.configs.base import get_config

    runs, res, dialogues = dirs
    d = next(x for x in dialogues if x.n_turns >= 2)
    broken = "SELECT nada FROM ninguna"
    answers = {q: (broken if i == 1 else g) for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=True))}
    client = FakeClient(model="simulado", answers=answers)
    config = get_config("A-min", client=client)
    store = RunStore("amin", runs, res)
    meta = {"path": "train_s2026_n3.json", "sha256": "x"}
    run_dialogues(
        config, [d], store, new_run("amin", config, client, meta, 1.0), OfficialMetrics(sparc_root), sparc_root
    )
    rec2 = next(r for r in store.read_turns() if r.turn == 2)
    assert rec2.output.details["agentic"]["reason"] == "no_change"  # el simulado repite el mismo SQL

    page = make_client(dirs).get(f"/runs/amin/dialogues/{d.index}").text
    assert "Corrección" in page
    assert "error de ejecución" in page
    assert "corrección sin cambio" in page
    assert "no such table: ninguna" in page
