"""Conversación con y sin estado: se ve completa al abrirla y se reproduce en el orden de las ejecuciones."""

import json

import pytest

from schema_agent.paths import ARTEFACTO
from schema_agent.ui.app import UISettings, create_app
from schema_agent.ui.compare import ComparisonUnavailable, load_comparison
from schema_agent.ui.fmt import num, signed

from .test_accesibilidad import CONTRAST_JS

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def compare_url():
    """Servidor sobre los registros del gate (`runs/`, sin versionar): se omite si no están en esta copia."""
    import socket
    import threading
    import time

    import uvicorn

    s = UISettings()
    try:
        comparison = load_comparison(s.comparison_path, s.runs_dir, s.resultados_dir)
    except ComparisonUnavailable as e:
        pytest.skip(f"sin los registros del gate: {e}")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(s), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}", comparison
    server.should_exit = True
    thread.join(10)


def test_reproduccion_en_el_orden_de_las_ejecuciones(page, compare_url):
    url, c = compare_url
    page.emulate_media(reduced_motion="reduce")
    expected = c.conversation(c.example)
    turns = page.locator("[data-turn]")

    page.goto(f"{url}/compare/dialogues/{c.example}")
    assert turns.evaluate_all("els => els.every(e => e.offsetHeight > 0)")  # sin reproducir, se lee entera

    page.goto(f"{url}/runs/{c.a.run.run_id}")
    page.get_by_role("link", name="Reproducir una conversación").click()
    page.wait_for_url("**#reproducir")
    assert turns.evaluate_all("els => els.every(e => e.offsetHeight === 0)")
    last = expected[-1]
    for side, other in (("a", "b"), ("b", "a")):  # una configuración cada vez, sin adelantar la comparación
        page.locator("#replay").click()
        page.locator(f"#replay[data-done='{side}{len(expected)}']").wait_for()
        assert page.locator(f"[data-side='{side}']:visible").count() == len(expected)
        assert page.locator(f"[data-side='{other}']:visible").count() == 0
        assert page.locator("[data-step='change']:visible").count() == 0
        assert page.locator(f"[data-total='{side}-tokens']").inner_text() == num(last[f"total_{side}"].tokens)
        assert page.locator("[data-total='tokens']").inner_text() == "—"
        ex = last[f"total_{side}"]
        assert page.locator(f"[data-total='{side}-ex']").inner_text() == f"{ex.ex} de {ex.turns}"
        for i, t in enumerate(expected):  # la respuesta esperada sale de ejecutar el SQL de referencia
            shown = page.locator("[data-step='reference']").nth(i).inner_text()
            assert t["gold_sql"].split()[-1] in shown and str(t["gold"].rows[0][0]) in shown
    page.get_by_role("button", name="Comparar").click()
    page.locator("#replay[data-done='c']").wait_for()
    assert page.locator("[data-side]:visible").count() == 2 * len(expected)
    assert page.locator("[data-total='tokens']").inner_text() == f"{signed(last['total_tokens'])} %"
    assert page.locator(".is-pending").count() == 0


def test_cifras_del_gate(page, compare_url):
    url, c = compare_url
    page.goto(url + "/compare")
    gate = json.loads((ARTEFACTO / "resultados/exploracion/r21/compuerta.json").read_text(encoding="utf-8"))
    a, b = c.sides()
    assert b.tokens / a.tokens == pytest.approx(gate["agrupado"]["ratio"], abs=1e-6)  # mismo cálculo que la compuerta
    values = page.locator(".ar-figure-value").all_inner_texts()
    assert values[0] == "−49 %" and values[3] == "Superado"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_contraste(page, compare_url, theme):
    url, c = compare_url
    page.emulate_media(color_scheme=theme, reduced_motion="reduce")
    for path in ("/compare", f"/compare/dialogues/{c.example}"):
        page.goto(url + path)
        assert page.evaluate(CONTRAST_JS) == []
