"""Conductor de diálogos (FR-005, FR-006, FR-008):
entrada del turno → configuración → ejecución → métricas → registro.
"""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from schema_agent.configs.base import Configuration
from schema_agent.data.schema import DbSchema, get_schema
from schema_agent.data.sparc import db_path
from schema_agent.harness.sql_exec import execute
from schema_agent.harness.turn_input import build_turn_input
from schema_agent.llm.client import BudgetExceeded, ContextOverflow, LLMClient, RetriesExhausted
from schema_agent.metrics.official import EVAL_CODE, OfficialMetrics, aggregate
from schema_agent.models import (
    ConfigOutput,
    Dialogue,
    Execution,
    MetricsSummary,
    Run,
    TurnRecord,
    turn_group,
)
from schema_agent.paths import RUNS
from schema_agent.runlog.store import RunStore, now_iso


class RunStopped(Exception):
    def __init__(self, state: str, reason: str):
        super().__init__(f"{state}: {reason}")
        self.state = state
        self.reason = reason


def make_run_id(config: str, split: str, seed: int, when: datetime | None = None) -> str:
    when = when or datetime.now()
    return f"{when:%Y%m%d-%H%M%S}_{config}_{split}_s{seed}"


def allocate_run_id(config: str, split: str, seed: int, runs_dir: Path = RUNS) -> str:
    """Identificador nuevo; reserva su carpeta con `mkdir` (atómico), de modo que dos lanzamientos en el mismo
    segundo reciben identificadores distintos (sufijo -2, -3…)."""
    base = make_run_id(config, split, seed)
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_id, k = base, 1
    while True:
        try:
            (runs_dir / run_id).mkdir()
            return run_id
        except FileExistsError:
            k += 1
            run_id = f"{base}-{k}"


class PreregError(Exception):
    """El registro previo no existe, no está versionado o tiene cambios sin commit (R11)."""


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)


def check_prereg(path: Path | str, repo: Path | str) -> dict[str, str]:
    """Exige el registro previo versionado y sin cambios (ni en el índice); devuelve {path, sha256, commit}, con la ruta
    relativa a la raíz del repositorio y el último commit que lo modificó (R11, SC-004)."""
    p, root = Path(path).resolve(), Path(repo).resolve()
    if not p.is_file():
        raise PreregError(f"el registro previo {path} no existe")
    try:
        rel = p.relative_to(root).as_posix()
    except ValueError as e:
        raise PreregError(f"el registro previo {path} está fuera del repositorio") from e
    if _git(root, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
        raise PreregError(f"el registro previo {rel} no está versionado")
    if _git(root, "status", "--porcelain", "--", rel).stdout.strip():
        raise PreregError(f"el registro previo {rel} tiene cambios sin commit")
    commit = _git(root, "log", "-1", "--format=%H", "--", rel).stdout.strip()
    return {"path": rel, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "commit": commit}


def schema_size(schema: DbSchema, details: dict[str, Any]) -> dict[str, int]:
    """Tablas y columnas del esquema que recibió la generación (005, FR-007): el subesquema registrado por C-min y
    A-min-estado (`details["restricted"]`) o, si no lo hay o recurre al esquema completo, el esquema de la base."""
    restricted = details.get("restricted")
    if restricted and not restricted.get("full_schema"):
        tables = [t for t in restricted["tables"] if t in schema.columns]
    else:
        tables = list(schema.tables)
    return {"tables": len(tables), "columns": sum(len(schema.columns[t]) for t in tables)}


def data_record(level: str | None, root: Path | str | None) -> dict[str, str]:
    """Registro de la raíz de datos para `run.json` (005, R2): vacío si se usa la copia de SParC por defecto."""
    if root is None:
        return {}
    from schema_agent.data.sparc import sha256_file

    tables = Path(root) / "tables.json"
    return {"level": level or "", "root": str(root), "tables_sha256": sha256_file(tables) if tables.is_file() else ""}


def public_data(data: Mapping[str, str]) -> dict[str, str]:
    """La raíz de datos para informes versionados: ruta relativa al repositorio (sin rutas locales; 005, R2)."""
    out = dict(data)
    if out.get("root"):
        from schema_agent.paths import ARTEFACTO

        root = Path(out["root"]).resolve()
        try:
            out["root"] = root.relative_to(ARTEFACTO.parent.resolve()).as_posix()
        except ValueError:
            out["root"] = root.name
    return out


def new_run(
    run_id: str,
    config: Configuration,
    client: LLMClient,
    sample: dict,
    budget_usd: float,
    prereg: dict[str, str] | None = None,
    data: dict[str, str] | None = None,
) -> Run:
    ts = now_iso()
    return Run(
        run_id=run_id,
        config=config.name,
        config_version=config.version,
        prompt_sha256=getattr(config, "prompt_sha256", ""),
        params_sha256=getattr(config, "params_sha256", ""),
        prereg=dict(prereg or {}),
        deps=dict(getattr(config, "deps", {})),
        model=client.model,
        model_version="",
        decoding=client.decoding_record(),
        sample=sample,
        budget_usd=budget_usd,
        estimated_cost_usd=0.0,
        estimated_cost_upper_usd=0.0,
        spent_usd=0.0,
        started_at=ts,
        updated_at=ts,
        state="planned",
        eval_code=dict(EVAL_CODE),
        data=dict(data or {}),
    )


def resume_mismatches(
    run: Run,
    config: Configuration,
    client: LLMClient,
    sample_sha256: str,
    prereg: dict[str, str] | None = None,
    data: dict[str, str] | None = None,
) -> list[str]:
    """Diferencias entre lo registrado en la ejecución y lo que se usaría al reanudarla. Si hay alguna, reanudar
    mezclaría dos experimentos en un mismo resumen (constitución, principio III)."""
    now = {
        "configuración": (run.config, config.name),
        "modelo": (run.model, client.model),
        "versión de la configuración": (run.config_version, config.version),
        "huella del prompt": (run.prompt_sha256, getattr(config, "prompt_sha256", "")),
        "huella de los parámetros del estado": (run.params_sha256, getattr(config, "params_sha256", "")),
        "decodificación": (run.decoding, client.decoding_record()),
        "huella de la muestra": (run.sample.get("sha256"), sample_sha256),
        "registro previo": (run.prereg, dict(prereg or {})),
        "dependencias": (run.deps, dict(getattr(config, "deps", {}))),
        "raíz de datos": (run.data, dict(data or {})),
    }
    return [f"{k}: registrada {a!r}, actual {b!r}" for k, (a, b) in now.items() if a != b]


def _record_input(ti) -> dict:
    d = ti.to_dict()
    ddl = d.pop("schema_ddl")
    d["schema_sha256"] = hashlib.sha256(ddl.encode("utf-8")).hexdigest()
    return d


def _sync_spent(run: Run, client: LLMClient | None) -> None:
    """Al parar a mitad de un turno, las llamadas ya hechas no están en ningún registro de turno; su coste se pasa a
    `run.json` (en `spent_usd` y, aparte, en `partial_turn_usd`) para que el gasto registrado sea el real (004/FR-018).
    Al reanudar, el turno incompleto se repite entero."""
    if client is None:
        return
    partial = client.spent_usd - run.spent_usd
    if partial > 0:
        run.partial_turn_usd += partial
        run.spent_usd = client.spent_usd


def run_dialogues(
    config: Configuration,
    dialogues: list[Dialogue],
    store: RunStore,
    run: Run,
    metrics: OfficialMetrics,
    sparc_root: Path | str | None = None,
    on_turn=None,
    client: LLMClient | None = None,
) -> MetricsSummary:
    """Recorre los diálogos; reanuda en el primer turno sin registro de cada diálogo, con el historial predicho
    reconstruido desde `turns.jsonl` (FR-013). Devuelve el resumen al completar."""
    done: dict[int, dict[int, TurnRecord]] = {}
    for r in store.read_turns():
        done.setdefault(r.dialogue_index, {})[r.turn] = r
    client = client or getattr(config, "client", None)
    if client is not None:  # el cliente común aplica el límite antes de cada llamada (SC-006)
        client.budget_usd = run.budget_usd
        client.spent_usd = run.spent_usd
    if run.state != "running":
        run.transition("running")
    store.write_run(run)
    try:
        for d in dialogues:
            recorded = done.get(d.index, {})
            if len(recorded) == d.n_turns:
                continue
            schema = get_schema(d.db_id, sparc_root)
            db_file = db_path(d.db_id, sparc_root)
            predicted = [recorded[t].output.sql for t in sorted(recorded)]
            config.start_dialogue(d.db_id)
            for t in range(len(recorded) + 1, d.n_turns + 1):
                ti = build_turn_input(d.questions, predicted, t, schema.ddl, d.db_id)
                try:
                    output = config.answer(ti)
                    status = "ok" if output.sql else "empty_sql"
                except ContextOverflow as e:
                    output = ConfigOutput(sql="", raw_response=str(e), llm_calls=[])
                    status = "context_overflow"
                if run.data:  # solo en las ejecuciones con raíz explícita (S4, run.json): S1–S3 sin cambios
                    output.details["schema_size"] = schema_size(schema, output.details)
                gold = d.gold_sql[t - 1]
                execution = execute(db_file, output.sql) if output.sql else Execution(ok=False, error="sin SQL")
                score = metrics.score_turn(d.db_id, output.sql, gold)
                record = TurnRecord(
                    run_id=run.run_id,
                    dialogue_index=d.index,
                    db_id=d.db_id,
                    turn=t,
                    input=_record_input(ti),
                    output=output,
                    gold_sql=gold,
                    execution=execution,
                    status=status,
                    qm=score.qm,
                    ex=score.ex,
                    qm_parse_failed=score.qm_parse_failed and bool(output.sql),
                    turn_group=turn_group(t),
                )
                store.append_turn(record)
                predicted.append(output.sql)
                for c in output.llm_calls:
                    run.spent_usd += c.cost_usd
                    run.model_version = c.model_version or run.model_version
                store.write_run(run)
                if on_turn:
                    on_turn(record)
    except BudgetExceeded as e:
        _sync_spent(run, client)
        run.transition("stopped_budget")
        store.write_run(run)
        raise RunStopped("stopped_budget", str(e)) from e
    except RetriesExhausted as e:
        _sync_spent(run, client)
        run.transition("stopped_error")
        store.write_run(run)
        raise RunStopped("stopped_error", str(e)) from e
    except KeyboardInterrupt:
        _sync_spent(run, client)
        run.transition("interrupted")
        store.write_run(run)
        raise
    except Exception as e:  # error permanente del proveedor, del registro, etc.: la ejecución queda reanudable
        _sync_spent(run, client)
        run.transition("stopped_error")
        store.write_run(run)
        raise RunStopped("stopped_error", f"{type(e).__name__}: {e}") from e
    run.transition("completed")
    store.write_run(run)
    summary = summarize(store.read_turns(), run)
    store.write_summary(summary)
    return summary


def summarize(records: list[TurnRecord], run: Run) -> MetricsSummary:
    agg = aggregate(
        [
            {
                "dialogue_index": r.dialogue_index,
                "turn": r.turn,
                "qm": r.qm,
                "ex": r.ex,
                "qm_parse_failed": r.qm_parse_failed,
            }
            for r in records
        ]
    )
    calls = [c for r in records for c in r.output.llm_calls]
    return MetricsSummary(
        qm=agg["qm"],
        im=agg["im"],
        ex=agg["ex"],
        by_turn_group=agg["by_turn_group"],
        cost={
            "input_tokens": sum(c.input_tokens for c in calls),
            "output_tokens": sum(c.output_tokens for c in calls),
            "usd": sum(c.cost_usd for c in calls),
            "estimated_usd": run.estimated_cost_usd,
            "per_turn": [
                {"dialogue_index": r.dialogue_index, "turn": r.turn, **r.output.totals(with_retries=False)}
                for r in records
            ],
        },
        run=run.to_dict(),
        counts={
            "empty_sql": sum(r.status == "empty_sql" for r in records),
            "context_overflow": sum(r.status == "context_overflow" for r in records),
            "exec_errors": sum(
                bool(r.output.sql) and not r.execution.ok and not r.execution.timed_out for r in records
            ),
            "timeouts": sum(r.execution.timed_out for r in records),
            "qm_parse_failed": agg["qm_parse_failed"],
        },
    )
