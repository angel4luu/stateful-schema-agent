"""Lanzar con `simulado` y un límite bajo, ver el avance sin recargar, detenerse y reanudar (T043, SC-009)."""

import json
import re

import pytest

from .conftest import make_dirs, read_json, serve

pytestmark = pytest.mark.e2e

LOW_LIMIT = "0.0025"  # menor que la estimación de la muestra con `simulado`
HIGH_LIMIT = "1"


@pytest.fixture(scope="module")
def empty(tmp_path_factory):
    runs, res = make_dirs(tmp_path_factory.mktemp("lanzar"))
    with serve(runs, res, latency_s=0.3) as url:
        yield {"url": url, "runs": runs, "res": res}


def done_turns(page) -> int:
    text = page.locator("#ar-advance .ar-mono").inner_text()
    return int(re.search(r"turnos (\d+) /", text).group(1))


def test_lanzar_detener_reanudar(page, empty):
    page.goto(empty["url"] + "/new?model=simulado")
    cost = page.locator("#ar-cost")
    cost.get_by_text("USD").first.wait_for()  # estimación de `simulado` cargada
    page.fill("#budget", LOW_LIMIT)
    page.check("#confirm")
    launch = page.locator("#launch")
    launch.wait_for(state="attached")
    page.wait_for_function("!document.querySelector('#launch').disabled")
    launch.click()

    page.wait_for_url(re.compile(r".*/runs/[^/]+$"))
    run_id = page.url.rsplit("/", 1)[1]
    page.evaluate("window.__sin_recarga = true")
    page.locator("#ar-advance").wait_for()
    page.wait_for_function(
        "document.querySelector('#ar-advance') && /turnos [1-9]/.test(document.querySelector('#ar-advance').innerText)",
        timeout=20_000,
    )
    first = done_turns(page)
    page.wait_for_function(
        f"(() => {{ const m = /turnos (\\d+) \\//.exec(document.querySelector('#ar-advance')"
        f"?.innerText || ''); return m && +m[1] > {first}; }})()",
        timeout=20_000,
    )
    assert page.evaluate("window.__sin_recarga === true"), "el avance recargó la página"

    stopped = page.locator(".ar-stopped")
    stopped.wait_for(timeout=60_000)  # HX-Refresh al terminar muestra «Reanudar»
    assert "Detenida por límite de coste" in stopped.inner_text()
    run = read_json(empty["runs"] / run_id / "run.json")
    assert run["state"] == "stopped_budget" and run["spent_usd"] <= float(LOW_LIMIT)
    turns_before = (empty["runs"] / run_id / "turns.jsonl").read_text().splitlines()
    assert 0 < len(turns_before) < 66

    page.fill("#newlimit", HIGH_LIMIT)
    page.get_by_role("button", name="Reanudar").click()
    page.wait_for_url(f"**/runs/{run_id}")
    page.locator(".ar-figure").first.wait_for()
    page.wait_for_function("!document.querySelector('#ar-advance')", timeout=120_000)
    page.get_by_text("Completada").first.wait_for()

    run = read_json(empty["runs"] / run_id / "run.json")
    assert run["state"] == "completed"
    turns = [json.loads(line) for line in (empty["runs"] / run_id / "turns.jsonl").read_text().splitlines()]
    keys = [(t["dialogue_index"], t["turn"]) for t in turns]
    assert len(keys) == len(set(keys)) == 66, "la reanudación repitió o perdió turnos"
    assert [json.loads(x) for x in turns_before] == turns[: len(turns_before)]
    assert (empty["res"] / run_id / "resumen.json").is_file()
