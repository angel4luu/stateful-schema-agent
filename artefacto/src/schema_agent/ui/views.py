"""Datos de las pantallas, leídos de runs/ y resultados/ con runlog/store.py;
la interfaz no guarda nada propio (FR-016).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from schema_agent.models import MetricsSummary, Run, TurnRecord
from schema_agent.paths import ARTEFACTO
from schema_agent.runlog.store import RunStore

STATE_LABEL = {
    "planned": "Preparando",
    "running": "En curso",
    "completed": "Completada",
    "stopped_budget": "Detenida por límite de coste",
    "stopped_error": "Detenida por error",
    "interrupted": "Interrumpida",
    "cancelled": "Cancelada",
}
STATE_CLASS = {
    "planned": "running",
    "running": "running",
    "stopped_budget": "stopped",
    "stopped_error": "error",
    "interrupted": "stopped",
}
RESUMABLE = ("stopped_budget", "stopped_error", "interrupted")


def built_configs() -> set[str]:
    from schema_agent.configs.base import available

    return set(available())


@lru_cache(maxsize=16)
def _sample_json(path: str, mtime: float) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sample_file(resultados_dir: Path, name: str) -> Path:
    return resultados_dir / "muestras" / Path(name).name


def load_sample_meta(resultados_dir: Path, name: str) -> dict | None:
    p = sample_file(resultados_dir, name)
    if not p.exists():
        return None
    return _sample_json(str(p), p.stat().st_mtime)


DATOS = ARTEFACTO.parent / "datos_externos"
# Muestras cuyos diálogos no están en la copia de SParC: se lanzan con su propia raíz de datos (`--data-root`).
SAMPLE_ROOTS = {"r21_cosql": DATOS / "cosql_ampliado" / "n100", "ehrseqsql": DATOS / "ehrseqsql" / "raiz"}


def sample_root(name: str) -> Path | None:
    return next((root for prefix, root in SAMPLE_ROOTS.items() if Path(name).name.startswith(prefix)), None)


def list_samples(resultados_dir: Path) -> list[dict]:
    """Muestras que se pueden lanzar. Se omiten los repartos en grupos (no son muestras) y las de *dev*, reservado
    para la evaluación final (S8)."""
    out = []
    for p in sorted((resultados_dir / "muestras").glob("*.json")):
        d = _sample_json(str(p), p.stat().st_mtime)
        if "dialogues" not in d or d["split"] != "train" or "_dev_" in p.name:
            continue
        out.append(
            {
                "name": p.name,
                "split": d["split"],
                "seed": d["seed"],
                "n": d["n"],
                "turns": sum(x["n_turns"] for x in d["dialogues"]),
            }
        )
    return out


@dataclass
class RunView:
    run: Run
    summary: MetricsSummary | None  # registrado o, si la ejecución no terminó, calculado con los turnos registrados
    final: bool  # True si el resumen es el registrado
    records: list[TurnRecord] = field(default_factory=list)
    sample: dict | None = None
    done_turns: int = 0

    @property
    def total_turns(self) -> int | None:
        return sum(d["n_turns"] for d in self.sample["dialogues"]) if self.sample else None

    @property
    def state_label(self) -> str:
        return STATE_LABEL.get(self.run.state, self.run.state)

    @property
    def state_class(self) -> str:
        return STATE_CLASS.get(self.run.state, "")

    @property
    def resumable(self) -> bool:
        return self.run.state in RESUMABLE

    @property
    def active(self) -> bool:
        return self.run.state in ("planned", "running")

    def by_dialogue(self) -> dict[int, list[TurnRecord]]:
        out: dict[int, list[TurnRecord]] = {}
        for r in sorted(self.records, key=lambda r: (r.dialogue_index, r.turn)):
            out.setdefault(r.dialogue_index, []).append(r)
        return out


def dialogue_cells(records: list[TurnRecord], n_turns: int) -> tuple[list[TurnRecord | None], bool | None]:
    """Registro de cada turno del diálogo (None si falta) e IM: todos sus turnos aciertan en QM; None si el
    diálogo no está completo."""
    by_turn = {r.turn: r for r in records}
    cells = [by_turn.get(t) for t in range(1, n_turns + 1)]
    done = all(c is not None for c in cells)
    return cells, (all(c.qm for c in cells) if done else None)


def run_view(store: RunStore, resultados_dir: Path, with_records: bool = True, light: bool = False) -> RunView:
    """`light`: solo estado y número de turnos (consulta de avance cada 2 s): no lee ni resume turns.jsonl."""
    from schema_agent.harness.runner import summarize

    run = store.read_run()
    recorded = store.read_summary()
    records = store.read_turns() if not light and (with_records or recorded is None) else []
    if recorded is not None:
        summary, final = recorded, True
    elif records:
        summary, final = summarize(records, run), False
    else:
        summary, final = None, False
    return RunView(
        run=run,
        summary=summary,
        final=final,
        records=records,
        sample=load_sample_meta(resultados_dir, run.sample.get("path", "")),
        done_turns=len(records) if records else store.count_turns(),
    )


@lru_cache(maxsize=2)
def _dialogues(split: str):
    from schema_agent.data.sparc import load_dialogues

    return {d.index: d for d in load_dialogues(split)}


def dialogue_source(split: str, index: int):
    """Preguntas del diálogo desde la copia local de SParC (para turnos aún sin registro)."""
    try:
        return _dialogues(split).get(index)
    except FileNotFoundError:
        return None


ORIGIN_LABELS = {"state": "estado", "neighbour": "vecina", "candidate": "candidata", "fallback": "respaldo"}


TRIGGER_LABELS = {"error": "error de ejecución", "timeout": "tiempo agotado", "empty": "resultado vacío"}
REASON_LABELS = {
    "first_ok": "sin corrección",
    "corrected": "SQL corregido",
    "no_change": "corrección sin cambio",
    "kept_first_corrected_failed": "se conserva el primero: la corrección falla",
    "kept_first_corrected_unparsable": "se conserva el primero: corrección vacía o no analizable",
    "kept_first_corrected_empty": "se conserva el primero: la corrección sigue sin filas",
    "kept_first_correction_overflow": "se conserva el primero: la corrección no cabe en el contexto",
}


def _agentic(step: dict | None) -> dict | None:
    """Paso agéntico de S3 (004/FR-009): motivo, mensaje, primer SQL y regla del SQL final."""
    if step is None:
        return None
    correction = step.get("correction")
    out: dict = {"corrected": correction is not None, "reason": REASON_LABELS.get(step["reason"], step["reason"])}
    if correction is not None:
        out |= {
            "trigger": TRIGGER_LABELS.get(correction["trigger"], correction["trigger"]),
            "message": correction["message"],
            "first_sql": step["first"]["sql"],
        }
    escalated = step.get("escalated")  # Ag+E1/E2 (005, R16): el subesquema no bastó y responde el esquema completo
    if escalated is not None:
        out["escalated"] = {
            "trigger": TRIGGER_LABELS.get(escalated["trigger"], escalated["trigger"]),
            "first_sql": escalated["first"]["sql"],
        }
    return out


def turn_context(details: dict) -> dict | None:
    """Bloque de estado, subesquema (S2) y paso agéntico (S3) registrados en `details`; None si no hay (p. ej., P)."""
    block = details.get("state_block")
    restricted = details.get("restricted")
    agentic = _agentic(details.get("agentic"))
    if block is None and restricted is None and agentic is None:
        return None
    out: dict = {"state_block": block or "", "restricted": None, "agentic": agentic}
    if restricted is not None:
        out["restricted"] = {
            "full_schema": bool(restricted.get("full_schema")),
            "tables": [(t, ORIGIN_LABELS.get(o, o)) for t, o in restricted.get("tables", {}).items()],
        }
    return out
