"""Catálogo de componentes con datos de ejemplo (`/_componentes`, solo desarrollo; FR-021, T044)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from schema_agent.models import MetricsSummary, Run, Score
from schema_agent.ui.app import render
from schema_agent.ui.chart import turn_curve_svg
from schema_agent.ui.diff import word_diff
from schema_agent.ui.views import RunView

router = APIRouter()


def _example_run(run_id: str, state: str, spent: float) -> RunView:
    """Ejecución ficticia para el catálogo: los valores son ejemplos, no resultados."""
    run = Run(
        run_id=run_id,
        config="P",
        config_version="1",
        prompt_sha256="0" * 64,
        model="modelo-de-ejemplo",
        model_version="",
        decoding={"temperature": 0},
        sample={"path": "ejemplo.json", "sha256": "0"},
        budget_usd=0.5,
        estimated_cost_usd=0.19,
        estimated_cost_upper_usd=0.46,
        spent_usd=spent,
        started_at="2026-12-02T10:14:00",
        updated_at="2026-12-02T10:14:00",
        state=state,
    )
    summary = MetricsSummary(
        qm=Score(30, 61, 49.2),
        im=Score(6, 20, 30.0),
        ex=Score(35, 61, 57.4),
        by_turn_group={},
        cost={},
        run={},
        counts={},
    )
    return RunView(run=run, summary=summary if state == "completed" else None, final=True)


@router.get("/_componentes", response_class=HTMLResponse)
def components(request: Request):
    groups = {
        g: {"qm": {"pct": q}, "ex": {"pct": e}, "n_turns": n}
        for g, q, e, n in [("1", 70, 76, 20), ("2", 54, 61, 20), ("3", 44, 52, 13), ("4", 35, 44, 6), (">4", 0, 0, 0)]
    }
    pred, gold = word_diff("SELECT name FROM singer WHERE age > 30", "SELECT name FROM singer WHERE country = 'France'")
    return render(
        request,
        "componentes.html",
        {
            "actual": "components",
            "runs": [
                _example_run("2026-12-02_P_train_s2026", "completed", 0.21),
                _example_run("2026-12-01_P_train_s2026", "running", 0.04),
                _example_run("2026-11-30_P_train_s2026", "stopped_budget", 0.1),
            ],
            "tabs": [
                {"label": "Todas", "value": "", "selected": False, "disabled": False, "title": ""},
                {"label": "P", "value": "P", "selected": True, "disabled": False, "title": ""},
                {
                    "label": "R",
                    "value": "R",
                    "selected": False,
                    "disabled": True,
                    "title": "Disponible en el sprint S3",
                },
            ],
            "chart": turn_curve_svg(groups),
            "pred": pred,
            "gold": gold,
        },
    )
