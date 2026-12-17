"""Nueva ejecución (`/new`), estimación (`POST /estimate`), lanzamiento y reanudación (FR-010, FR-013, FR-018)."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from schema_agent.configs.base import catalogue
from schema_agent.models import Run
from schema_agent.runlog.lock import LockBusy, acquire, release, write_lock
from schema_agent.runlog.store import RunStore
from schema_agent.ui.app import RunInProgress, render
from schema_agent.ui.routes.runs import refresh_state, store_or_404
from schema_agent.ui.views import RESUMABLE, built_configs, list_samples, run_view, sample_file, sample_root

router = APIRouter()
MISSING_KEY = "Falta GEMINI_API_KEY en el archivo .env de la raíz del repositorio."


def models() -> list[str]:
    from schema_agent.llm.client import load_prices

    return sorted(load_prices(), key=lambda m: (m != "simulado", m))


@dataclass
class FormState:
    config: str = "P"
    sample: str = ""
    model: str = ""
    budget: str = ""
    confirm: bool = False

    @classmethod
    def from_form(
        cls,
        config: str = Form("P"),
        sample: str = Form(""),
        model: str = Form(""),
        budget: str = Form(""),
        confirm: str | None = Form(None),
    ) -> FormState:
        """Dependencia de FastAPI: el formulario de nueva ejecución."""
        return cls(config=config, sample=sample, model=model, budget=budget, confirm=confirm is not None)

    def budget_value(self) -> float | None:
        try:
            v = float(self.budget.replace(",", "."))
        except ValueError:
            return None
        return v if v > 0 else None


def estimate_for(request: Request, f: FormState) -> tuple[object | None, str | None]:
    """Misma función que `arnes estimate`; se guarda en memoria por (configuración, muestra, modelo)."""
    s = request.app.state.settings
    key = (f.config, f.sample, f.model)
    if key in s.estimate_cache:
        return s.estimate_cache[key], None
    try:
        from schema_agent.harness.context import load_context
        from schema_agent.harness.estimate import estimate

        _, dialogues, client, config = load_context(
            f.config, sample_file(s.resultados_dir, f.sample), f.model, sample_root(f.sample)
        )
        e = estimate(config, client, dialogues)
    except Exception as exc:  # se muestra en el panel; nunca incluye la clave  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"
    s.estimate_cache[key] = e
    return e, None


def validate(request: Request, f: FormState, lock, samples: list[dict]) -> list[tuple[str, str]]:
    """Reglas de lanzamiento, en un solo lugar (FR-018): pares (error del envío, pista junto al botón)."""
    s = request.app.state.settings
    rules = [
        (not s.has_key(), MISSING_KEY, "Falta la clave del proveedor."),
        (lock is not None, "Hay una ejecución en curso.", "Hay una ejecución en curso."),
        (
            f.budget_value() is None,
            "El límite en USD es obligatorio y debe ser mayor que 0.",
            "Indique el límite en USD.",
        ),
        (not f.confirm, "Marque la confirmación de gasto para lanzar.", "Marque la confirmación de gasto."),
        (f.config not in built_configs(), f"La configuración {f.config} aún no está construida.", ""),
        (all(x["name"] != f.sample for x in samples), "Elija una muestra existente.", ""),
        (f.model not in models(), "Elija un modelo con precio en config/precios.toml.", ""),
    ]
    return [(error, hint) for failed, error, hint in rules if failed]


def form_ctx(request: Request, f: FormState, errors: list[str] | None = None, with_estimate: bool = True) -> dict:
    s = request.app.state.settings
    lock = refresh_state(request)
    samples = list_samples(s.resultados_dir)
    if not f.sample and samples:
        f.sample = samples[0]["name"]
    all_models = models()
    if not f.model:
        f.model = next((m for m in all_models if m != "simulado"), all_models[0])
    est, est_error = estimate_for(request, f) if (with_estimate and s.has_key() and f.sample) else (None, None)
    issues = validate(request, f, lock, samples)
    return {
        "actual": "new",
        "f": f,
        "samples": samples,
        "models": all_models,
        "lock": lock,
        "configs": [{"name": e.name, "sprint": e.sprint, "desc": e.description, "built": e.built} for e in catalogue()],
        "est": est,
        "est_error": est_error,
        "budget": f.budget_value(),
        "can_launch": not issues,
        "hint": next((h for _, h in issues if h), ""),
        "errors": errors or [],
    }


@router.get("/new", response_class=HTMLResponse)
def new_form(request: Request, config: str = "P", model: str = ""):
    f = FormState(config=config if config in built_configs() else "P", model=model if model in models() else "")
    return render(request, "nueva.html", form_ctx(request, f, with_estimate=False))


@router.post("/estimate", response_class=HTMLResponse)
def estimate_partial(request: Request, f: FormState = Depends(FormState.from_form)):
    return render(request, "parciales/estimacion.html", {**form_ctx(request, f), "partial": True})


def _spawn(request: Request, args: list[str], run_id: str) -> None:
    """Lanza el proceso y espera a que deje la ejecución activa en `run.json` (planned o running).

    Sin esta espera, el detalle respondería 404 tras lanzar o seguiría mostrando «Detenida» tras reanudar,
    sin consultar el avance.
    """
    s = request.app.state.settings
    try:  # el bloqueo se toma antes de lanzar: de dos envíos simultáneos, solo uno lanza
        acquire(run_id, s.runs_dir, pid=os.getpid())
    except LockBusy as e:
        raise RunInProgress(e.lock.run_id) from e
    try:
        pid = s.launcher(args, s.runs_dir / f"{run_id}.log")
    except BaseException:
        release(run_id, s.runs_dir)
        raise
    write_lock(run_id, pid, s.runs_dir)
    store = RunStore(run_id, s.runs_dir, s.resultados_dir)
    deadline = time.monotonic() + s.launch_wait_s
    while time.monotonic() < deadline:
        if store.exists() and store.read_run().state not in RESUMABLE:
            break
        time.sleep(0.1)


@router.post("/runs")
def launch(request: Request, f: FormState = Depends(FormState.from_form)):
    from schema_agent.harness.runner import allocate_run_id

    s = request.app.state.settings
    lock = refresh_state(request)
    if lock is not None:
        raise RunInProgress(lock.run_id)
    samples = list_samples(s.resultados_dir)
    errors = [e for e, _ in validate(request, f, lock, samples)]
    if errors:
        return render(request, "nueva.html", form_ctx(request, f, errors), status_code=422)
    meta = next(x for x in samples if x["name"] == f.sample)
    run_id = allocate_run_id(f.config, meta["split"], meta["seed"], s.runs_dir)
    _spawn(
        request,
        [
            "run",
            "--config",
            f.config,
            "--sample",
            str(sample_file(s.resultados_dir, f.sample)),
            "--model",
            f.model,
            "--budget-usd",
            str(f.budget_value()),
            "--new-run-id",
            run_id,
            "--yes",
            *(["--data-root", str(root)] if (root := sample_root(f.sample)) else []),
        ],
        run_id,
    )
    return RedirectResponse(f"/runs/{run_id}", status_code=303)


def _data_args(run: Run) -> list[str]:
    """La misma raíz de datos con que se lanzó la ejecución (005, R2)."""
    if run.data.get("level"):
        return ["--level", run.data["level"]]
    return ["--data-root", run.data["root"]] if run.data.get("root") else []


@router.post("/runs/{run_id}/resume")
def resume(request: Request, run_id: str, budget: str = Form("")):
    s = request.app.state.settings
    store: RunStore = store_or_404(request, run_id)
    lock = refresh_state(request)
    if lock is not None:
        raise RunInProgress(lock.run_id)
    view = run_view(store, s.resultados_dir, with_records=False)
    value = FormState(budget=budget).budget_value()
    error = None
    if not s.has_key():
        error = MISSING_KEY
    elif not view.resumable:
        error = f"La ejecución está en estado «{view.state_label}» y no se puede reanudar."
    elif value is None or value <= view.run.spent_usd:
        error = "El nuevo límite debe ser mayor que lo ya gastado."
    if error:
        return render(
            request, "error.html", {"code": 422, "message": error, "run_id": run_id, "actual": "runs"}, status_code=422
        )
    run = view.run
    _spawn(
        request,
        [
            "run",
            "--config",
            run.config,
            "--sample",
            str(sample_file(s.resultados_dir, run.sample["path"])),
            "--model",
            run.model,
            "--budget-usd",
            str(value),
            "--run-id",
            run_id,
            "--yes",
            *_data_args(run),
        ],
        run_id,
    )
    return RedirectResponse(f"/runs/{run_id}", status_code=303)
