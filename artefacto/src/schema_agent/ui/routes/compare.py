"""Comparación con y sin estado (`/compare`) y conversación turno a turno (`/compare/dialogues/{index}`)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from schema_agent.agentic.expanded import EMBED_BUDGET_USD
from schema_agent.ui.app import render
from schema_agent.ui.compare import Comparison, ComparisonUnavailable, change_pct, load_comparison

router = APIRouter()


def comparison_or_404(request: Request) -> Comparison:
    s = request.app.state.settings
    try:
        return load_comparison(s.comparison_path, s.runs_dir, s.resultados_dir)
    except ComparisonUnavailable as e:
        raise HTTPException(404, f"Faltan los registros de la comparación ({e}).") from e


@router.get("/compare", response_class=HTMLResponse)
def compare(request: Request):
    c = comparison_or_404(request)
    a, b = c.sides()
    fa, fb = c.sides(lambda r: r.turn >= 2)
    less, total = c.dialogues_saved()
    ctx = {
        "actual": "compare",
        "c": c,
        "g": c.gate["agrupado"],
        "passed": c.gate["veredicto"] == "superada",
        "a": a,
        "b": b,
        "fa": fa,
        "fb": fb,
        "usd_change": change_pct(a.usd, b.usd),
        "groups": c.groups(),
        "less": less,
        "total": total,
        "embed_cap": EMBED_BUDGET_USD,
    }
    return render(request, "comparacion.html", ctx)


@router.get("/compare/dialogues/{index}", response_class=HTMLResponse)
def conversation(request: Request, index: int):
    c = comparison_or_404(request)
    turns = c.conversation(index)
    if turns is None:
        raise HTTPException(404, f"El diálogo #{index} no forma parte de esta comparación.")
    db_id = c.a.by_dialogue()[index][0].db_id
    return render(
        request,
        "conversacion.html",
        {"actual": "compare", "c": c, "index": index, "db_id": db_id, "turns": turns, "last": turns[-1]},
    )
