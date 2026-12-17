"""Ejecuciones (`/`), detalle (`/runs/{id}`) y avance (`/runs/{id}/progress`) (FR-017, FR-019)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from schema_agent.configs.base import catalogue
from schema_agent.runlog.lock import active_lock, reconcile
from schema_agent.runlog.store import RunStore, list_runs
from schema_agent.ui.app import reap_children, render
from schema_agent.ui.chart import turn_curve_svg
from schema_agent.ui.compare import example_for
from schema_agent.ui.names import THESIS_NAMES, thesis_name
from schema_agent.ui.views import dialogue_cells, run_view

router = APIRouter()


def refresh_state(request: Request):
    """Retira bloqueos abandonados y marca como interrumpidas las ejecuciones cuyo proceso terminó."""
    s = request.app.state.settings
    reap_children()
    reconcile(s.runs_dir)
    return active_lock(s.runs_dir)


def short_label(entry) -> tuple[str, bool]:
    """Etiqueta de la pestaña (código de la tesis) y si es una variante descartada, que va en el grupo plegado."""
    name = THESIS_NAMES.get(entry.name)
    return name or thesis_name(entry.name) or entry.label, name is None


def tabs(selected: str | None) -> list[dict]:
    out = [{"label": "Todas", "value": "", "selected": not selected, "disabled": False, "title": "", "extra": False}]
    for e in catalogue():
        label, extra = short_label(e)
        out.append(
            {
                "label": label,
                "value": e.name,
                "selected": selected == e.name,
                "disabled": not e.built,
                "title": f"{e.name}: {e.description}" if e.built else f"Disponible en el sprint {e.sprint}",
                "extra": extra,
            }
        )
    return out


def store_or_404(request: Request, run_id: str) -> RunStore:
    s = request.app.state.settings
    if "/" in run_id or run_id.startswith("."):
        raise HTTPException(404, "No existe esa ejecución.")
    store = RunStore(run_id, runs_dir=s.runs_dir, resultados_dir=s.resultados_dir)
    if not store.exists():
        raise HTTPException(404, f"No existe la ejecución {run_id}.")
    return store


@router.get("/", response_class=HTMLResponse)
def runs_list(request: Request, config: str | None = None):
    s = request.app.state.settings
    lock = refresh_state(request)
    if config and config not in {e.name for e in catalogue()}:
        config = None
    views = []
    for run in list_runs(s.runs_dir):
        if config and run.config != config:
            continue
        store = RunStore(run.run_id, runs_dir=s.runs_dir, resultados_dir=s.resultados_dir)
        views.append(run_view(store, s.resultados_dir, with_records=False))
    ctx = {"actual": "runs", "tabs": tabs(config), "config": config or "", "views": views, "lock": lock}
    if request.headers.get("HX-Request") and request.headers.get("HX-Target") == "ar-runs":
        return render(request, "parciales/lista.html", ctx)
    return render(request, "ejecuciones.html", ctx)


@router.get("/runs/{run_id}", response_class=HTMLResponse)
def run_detail(request: Request, run_id: str):
    s = request.app.state.settings
    refresh_state(request)
    view = run_view(store_or_404(request, run_id), s.resultados_dir)
    chart = turn_curve_svg(view.summary.by_turn_group) if view.summary else ""
    by_dialogue = view.by_dialogue()
    dialogues = []
    for d in (view.sample or {}).get("dialogues", []):
        cells, im = dialogue_cells(by_dialogue.get(d["index"], []), d["n_turns"])
        dialogues.append({"index": d["index"], "db_id": d["db_id"], "cells": cells, "im": im})
    example = example_for(s.comparison_path, run_id)
    ctx = {"actual": "runs", "v": view, "chart": chart, "dialogues": dialogues, "example": example}
    return render(request, "detalle.html", ctx)


@router.get("/runs/{run_id}/progress", response_class=HTMLResponse)
def run_progress(request: Request, run_id: str):
    s = request.app.state.settings
    reap_children()
    lock = active_lock(s.runs_dir)  # retira el bloqueo si su proceso terminó; sin recorrer todas las ejecuciones
    store = store_or_404(request, run_id)
    view = run_view(store, s.resultados_dir, light=True)
    if view.active and (lock is None or lock.run_id != run_id):  # activa sin bloqueo: proceso terminado
        reconcile(s.runs_dir)
        view = run_view(store, s.resultados_dir, light=True)
    headers = None if view.active else {"HX-Refresh": "true"}  # al terminar, se recarga el detalle completo
    return render(request, "parciales/avance.html", {"v": view}, headers=headers)
