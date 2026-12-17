"""Recorrido de revisión: lista → ejecución → diálogo, con las cifras de `resumen.json` (T042, SC-008)."""

import pytest

from schema_agent.ui.fmt import pct, usd

from .conftest import COMPLETED, read_json

pytestmark = pytest.mark.e2e


def test_lista_ejecucion_dialogo(page, seeded):
    summary = read_json(seeded["res"] / COMPLETED / "resumen.json")
    run = read_json(seeded["runs"] / COMPLETED / "run.json")

    page.goto(seeded["url"] + "/")
    row = page.locator(".ar-row", has_text=COMPLETED)
    meta = row.locator(".ar-row-meta").inner_text()
    for k in ("im", "qm", "ex"):
        assert f"{k.upper()} {pct(summary[k]['pct'])}" in " ".join(meta.split())
    assert usd(run["spent_usd"]) in row.locator(".ar-row-cost").inner_text()

    row.get_by_role("link", name=COMPLETED).click()
    page.wait_for_url(f"**/runs/{COMPLETED}")
    figures = page.locator(".ar-figure")
    for i, k in enumerate(("im", "qm", "ex")):
        assert figures.nth(i).locator(".ar-figure-value").inner_text() == pct(summary[k]["pct"])
        assert f"{summary[k]['correct']} de {summary[k]['total']}" in figures.nth(i).inner_text()
    assert figures.nth(3).locator(".ar-figure-value").inner_text() == usd(run["spent_usd"])

    rows = page.locator(".ar-table tbody tr")
    assert rows.count() == len(summary["by_turn_group"])
    for i, (g, d) in enumerate(summary["by_turn_group"].items()):
        cells = rows.nth(i).locator("td").all_inner_texts()
        assert cells[0] == ("> 4" if g == ">4" else g)
        assert cells[1] == str(d["n_turns"])
        if d["n_turns"]:
            assert cells[2] == pct(d["qm"]["pct"]) and cells[3] == pct(d["ex"]["pct"])
        else:
            assert cells[2] == cells[3] == "—"
    for key in ("empty_sql", "context_overflow", "exec_errors", "timeouts", "qm_parse_failed"):
        assert str(summary["counts"][key]) in page.locator(".ar-fails").inner_text()

    d0 = seeded["dialogues"][1]
    page.get_by_role("link", name=f"#{d0.index}", exact=True).click()
    page.wait_for_url(f"**/dialogues/{d0.index}")
    turns = page.locator(".ar-turn")
    assert turns.count() == d0.n_turns
    records = [
        r
        for r in map(__import__("json").loads, (seeded["runs"] / COMPLETED / "turns.jsonl").read_text().splitlines())
        if r["dialogue_index"] == d0.index
    ]
    for i, q in enumerate(d0.questions):
        t = turns.nth(i)
        assert q in t.inner_text()
        scores = " ".join(t.locator(".ar-turn-scores").inner_text().split())
        rec = next(r for r in records if r["turn"] == i + 1)
        assert f"QM {'✓' if rec['qm'] else '✗'}" in scores and f"EX {'✓' if rec['ex'] else '✗'}" in scores
