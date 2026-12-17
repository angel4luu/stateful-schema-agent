"""Interfaz web local del arnés (US4, contracts/ui.md): FastAPI + Jinja2 + HTMX, solo en 127.0.0.1 (FR-016)."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from schema_agent.paths import ARTEFACTO, RESULTADOS, RUNS
from schema_agent.ui import fmt, names

UI = Path(__file__).resolve().parent


class RunInProgress(Exception):
    def __init__(self, run_id: str):
        super().__init__(run_id)
        self.run_id = run_id


def default_has_key() -> bool:
    """Solo comprueba que la clave existe; su valor nunca sale de llm/client.py (FR-020)."""
    from schema_agent.llm.client import MissingApiKey, load_api_key

    try:
        load_api_key()
        return True
    except MissingApiKey:
        return False


def default_launcher(args: list[str], log_path: Path) -> int:
    """Lanza `arnes run … --yes` como proceso aparte: sigue aunque se cierre la interfaz (R10)."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "ab")  # noqa: SIM115
    proc = subprocess.Popen(
        [sys.executable, "-m", "schema_agent.cli", *args],
        cwd=ARTEFACTO,
        stdout=log,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    _CHILDREN.append(proc)
    return proc.pid


_CHILDREN: list[subprocess.Popen] = []


def reap_children() -> None:
    """Recoge los procesos lanzados que ya terminaron (evita zombis que parecerían vivos)."""
    for p in list(_CHILDREN):
        if p.poll() is not None:
            _CHILDREN.remove(p)


@dataclass
class UISettings:
    runs_dir: Path = RUNS
    resultados_dir: Path = RESULTADOS
    comparison_path: Path = ARTEFACTO / "config" / "comparacion.toml"
    has_key: Callable[[], bool] = default_has_key
    launcher: Callable[[list[str], Path], int] = default_launcher
    estimate_cache: dict = field(default_factory=dict)
    launch_wait_s: float = 10.0  # espera a que el proceso lanzado escriba run.json
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost")


def create_app(settings: UISettings | None = None) -> FastAPI:
    settings = settings or UISettings()
    app = FastAPI(title="Arnés", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.mount("/static", StaticFiles(directory=UI / "static"), name="static")

    templates = Jinja2Templates(directory=UI / "templates")
    env = templates.env
    env.filters.update(pct=fmt.pct, usd=fmt.usd, num=fmt.num, when=fmt.when, signed=fmt.signed)
    env.filters.update(config_name=names.display_name, dataset=names.dataset_label)
    app.state.templates = templates

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        """Solo atiende a la propia máquina: el nombre del servidor debe ser local (evita el *DNS rebinding*) y un
        envío (POST) debe venir de una página de la propia interfaz. Sin esto, cualquier página abierta en el
        navegador podría lanzar una ejecución con gasto real (FR-016, FR-018)."""
        host = request.headers.get("host", "")
        if urlsplit(f"//{host}").hostname not in settings.allowed_hosts:
            return PlainTextResponse("Servidor no permitido.", status_code=403)
        if request.method == "POST":
            origin = request.headers.get("origin") or request.headers.get("referer")
            if origin and urlsplit(origin).netloc != host:
                return PlainTextResponse("Origen no permitido.", status_code=403)
        return await call_next(request)

    from schema_agent.ui.routes import compare, dev, dialogues, launch, runs

    for module in (runs, dialogues, compare, launch, dev):
        app.include_router(module.router)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return templates.TemplateResponse(
            request,
            "error.html",
            {"code": exc.status_code, "message": exc.detail if isinstance(exc.detail, str) else "", "actual": ""},
            status_code=exc.status_code,
        )

    @app.exception_handler(RunInProgress)
    async def busy(request: Request, exc: RunInProgress):
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "code": 409,
                "message": "Ya hay una ejecución en curso; solo se permite una a la vez.",
                "run_id": exc.run_id,
                "actual": "",
            },
            status_code=409,
        )

    return app


def render(request: Request, name: str, ctx: dict, status_code: int = 200, headers: dict | None = None) -> HTMLResponse:
    s: UISettings = request.app.state.settings
    base = {"has_key": s.has_key()}
    return request.app.state.templates.TemplateResponse(
        request, name, {**base, **ctx}, status_code=status_code, headers=headers
    )
