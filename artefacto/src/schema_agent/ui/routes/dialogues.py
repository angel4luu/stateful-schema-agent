"""Diálogo de una ejecución (`/runs/{id}/dialogues/{index}`) (FR-017, US4-3)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from schema_agent.ui.app import render
from schema_agent.ui.diff import word_diff
from schema_agent.ui.routes.runs import store_or_404
from schema_agent.ui.views import dialogue_cells, dialogue_source, run_view, turn_context

router = APIRouter()


@router.get("/runs/{run_id}/dialogues/{index}", response_class=HTMLResponse)
def dialogue(request: Request, run_id: str, index: int):
    s = request.app.state.settings
    view = run_view(store_or_404(request, run_id), s.resultados_dir)
    metas = (view.sample or {}).get("dialogues", [])
    order = [d["index"] for d in metas]
    meta = next((d for d in metas if d["index"] == index), None)
    if meta is None:
        raise HTTPException(404, f"El diálogo #{index} no forma parte de esta ejecución.")
    pos = order.index(index)
    cells, im = dialogue_cells(view.by_dialogue().get(index, []), meta["n_turns"])
    source = dialogue_source(view.sample["split"], index) if im is None else None
    turns = []
    for t, r in enumerate(cells, start=1):
        if r is None:
            turns.append(
                {"n": t, "rec": None, "question": source.questions[t - 1] if source else "", "pred": [], "gold": []}
            )
            continue
        pred, gold = word_diff(r.output.sql, r.gold_sql)
        tot = r.output.totals()
        turns.append(
            {
                "n": t,
                "rec": r,
                "question": r.input.get("question", ""),
                "pred": pred,
                "gold": gold,
                "tokens_in": tot["input_tokens"],
                "tokens_out": tot["output_tokens"],
                "cost": tot["usd"],
                "retries": tot["retries"],
                "context": turn_context(r.output.details),
            }
        )
    return render(
        request,
        "dialogo.html",
        {
            "actual": "runs",
            "v": view,
            "meta": meta,
            "turns": turns,
            "im": im,
            "prev": order[pos - 1] if pos > 0 else None,
            "next": order[pos + 1] if pos + 1 < len(order) else None,
        },
    )
