"""Comparación con y sin estado: totales desde los registros, errores de configuración y lanzamiento con la raíz."""

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues, write_sample
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.paths import ARTEFACTO
from schema_agent.runlog.store import RunStore
from schema_agent.ui.app import UISettings, create_app
from schema_agent.ui.compare import change_pct, load_comparison, side
from schema_agent.ui.fmt import num
from schema_agent.ui.views import SAMPLE_ROOTS, list_samples, turn_context

PARAMS = ARTEFACTO / "config" / "estado_col.toml"


@pytest.fixture
def pair(tmp_path, sparc_root):
    """Dos ejecuciones simuladas de los mismos turnos y un `comparacion.toml` que las une."""
    from schema_agent.state.params import StateParams

    runs, res, cfg = tmp_path / "runs", tmp_path / "resultados", tmp_path / "config"
    cfg.mkdir()
    sample = draw_sample("train", 3, 2026, sparc_root)
    write_sample(sample, res / "muestras" / "train_s2026_n3.json")
    dialogues = sample_dialogues(sample, sparc_root)
    for run_id in ("a", "b"):
        client = FakeClient(
            model="simulado",
            answers={q: g for d in dialogues for q, g in zip(d.questions, d.gold_sql, strict=False)},
        )
        config = ConfigP(client=client)
        run = new_run(run_id, config, client, {"path": "train_s2026_n3.json", "sha256": "x"}, 1.0)
        run.params_sha256 = StateParams.load(PARAMS).sha256 if run_id == "b" else ""
        run_dialogues(config, dialogues, RunStore(run_id, runs, res), run, OfficialMetrics(sparc_root), sparc_root)
    (cfg / "estado_col.toml").write_bytes(PARAMS.read_bytes())
    ex = {"diff_pp": 1.14, "low_pp": -0.27, "high_pp": 2.55}
    gate = {
        "agrupado": {"reduction_pct": 49.0, "ratio_low": 0.49, "ratio_high": 0.53, "ex": ex},
        "veredicto": "superada",
        "partes": {"x": {"a": "a", "b": "b"}},
    }
    (res / "gate.json").write_text(json.dumps(gate), encoding="utf-8")
    toml = cfg / "comparacion.toml"
    toml.write_text(
        f'sin_estado = "a"\ncon_estado = "b"\ncompuerta = "gate.json"\nparametros = "estado_col.toml"\n'
        f"ejemplo = {dialogues[0].index}\n"
    )
    launched: list = []
    settings = UISettings(
        runs_dir=runs,
        resultados_dir=res,
        comparison_path=toml,
        has_key=lambda: True,
        launcher=lambda args, log: launched.append(args) or os.getpid(),
        launch_wait_s=0,
    )
    return settings, dialogues, launched


def client_of(settings) -> TestClient:
    return TestClient(create_app(settings), base_url="http://127.0.0.1")


def test_totales_y_acumulados_salen_de_los_registros(pair):
    s, dialogues, _ = pair
    c = load_comparison(s.comparison_path, s.runs_dir, s.resultados_dir)
    a, _ = c.sides()
    records = RunStore("a", s.runs_dir, s.resultados_dir).read_turns()
    assert a == side(records) and a.turns == sum(d.n_turns for d in dialogues)
    assert a.usd == pytest.approx(c.a.run.spent_usd)  # el coste mostrado es el que registró la ejecución
    d = dialogues[0]
    turns = c.conversation(d.index)
    assert [t["n"] for t in turns] == list(range(1, d.n_turns + 1))
    assert turns[-1]["total_a"].tokens == sum(t["a"]["tokens"] for t in turns)
    assert change_pct(200, 100) == -50 and change_pct(0, 1) == 0

    http = client_of(s)
    page = http.get("/compare").text
    assert num(a.tokens) in page and "Superado" in page and "−49 %" in page
    talk = http.get(f"/compare/dialogues/{d.index}").text
    assert all(f"{t['a']['tokens']}" in talk.replace(".", "") for t in turns) and "reproducir.js" in talk
    assert "Referencia" in talk and "Respuesta esperada" not in talk  # sin la base de la ejecución, solo su SQL
    assert http.get("/compare/dialogues/999999").status_code == 404
    assert f"/compare/dialogues/{d.index}#reproducir" in http.get("/runs/a").text  # entrada desde la ejecución


def test_comparacion_sin_registros_o_incoherente(pair):
    s, _, _ = pair
    text = s.comparison_path.read_text()
    s.comparison_path.write_text(text.replace('"b"', '"no-existe"'))
    r = client_of(s).get("/compare")
    assert r.status_code == 404 and "Faltan los registros" in r.text
    s.comparison_path.write_text(text.replace('con_estado = "b"', 'con_estado = "a"'))
    with pytest.raises(ValueError, match="compuerta"):  # veredicto de otro par de ejecuciones
        load_comparison(s.comparison_path, s.runs_dir, s.resultados_dir)


def test_muestras_omite_grupos_y_dev(pair):
    s, _, _ = pair
    folder = s.resultados_dir / "muestras"
    base = json.loads((folder / "train_s2026_n3.json").read_text())
    (folder / "s2_grupos_s2026.json").write_text(json.dumps({"seed": 2026, "groups": {}}))
    (folder / "r20_dev_s2026_n3.json").write_text(json.dumps({**base, "split": "dev"}))
    assert [x["name"] for x in list_samples(s.resultados_dir)] == ["train_s2026_n3.json"]
    assert client_of(s).get("/new").status_code == 200


def test_lanzar_cosql_usa_su_raiz_de_datos(pair):
    s, _, launched = pair
    folder = s.resultados_dir / "muestras"
    (folder / "r21_cosql_s2026_n900.json").write_bytes((folder / "train_s2026_n3.json").read_bytes())
    data = {"config": "P", "model": "simulado", "budget": "0.01", "confirm": "on"}
    r = client_of(s).post("/runs", data={**data, "sample": "r21_cosql_s2026_n900.json"}, follow_redirects=False)
    assert r.status_code == 303
    args = launched[0]
    assert Path(args[args.index("--data-root") + 1]) == SAMPLE_ROOTS["r21_cosql"]


def test_contexto_muestra_el_respaldo_con_el_esquema_completo():
    first = {"sql": "SELECT 0", "ok": True, "n_rows": 0}
    step = {"first": {"sql": "SELECT 1"}, "correction": None, "reason": "first_ok"}
    cx = turn_context({"agentic": {**step, "escalated": {"trigger": "empty", "first": first}}})
    assert cx["agentic"]["escalated"] == {"trigger": "resultado vacío", "first_sql": "SELECT 0"}
