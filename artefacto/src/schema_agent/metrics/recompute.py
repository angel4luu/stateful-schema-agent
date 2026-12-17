"""Recalcula las métricas de una ejecución desde turns.jsonl, sin llamar al modelo (FR-009, SC-005)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import MetricsSummary
from schema_agent.runlog.store import RunStore, _strip_paths


@dataclass
class RecomputeResult:
    summary: MetricsSummary
    differences: list[str] = field(default_factory=list)


def _diff(a: Any, b: Any, path: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            p = f"{path}.{k}" if path else str(k)
            if k not in a:
                out.append(f"{p}: falta en el recálculo")
            elif k not in b:
                out.append(f"{p}: falta en el resumen registrado")
            else:
                out += _diff(a[k], b[k], p)
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b, strict=False)) for d in _diff(x, y, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: recalculado {a!r} ≠ registrado {b!r}"]


def recompute(store: RunStore, metrics: OfficialMetrics) -> RecomputeResult:
    """Vuelve a puntuar cada turno con el código oficial (SQL producido frente a referencia), compara con las
    puntuaciones registradas, rehace el resumen y lo compara campo a campo con `resumen.json`."""
    from schema_agent.harness.runner import summarize

    run = store.read_run()
    records = store.read_turns()
    differences: list[str] = []
    for r in records:
        s = metrics.score_turn(r.db_id, r.output.sql, r.gold_sql)
        for name, new, old in (("qm", s.qm, r.qm), ("ex", s.ex, r.ex)):
            if new != old:
                differences.append(
                    f"diálogo {r.dialogue_index} turno {r.turn} {name}: recalculado {new} ≠ registrado {old}"
                )
                setattr(r, name, new)
    summary = summarize(records, run)
    recorded = store.read_summary()
    if recorded is None:
        differences.append("no hay resumen registrado")
    else:
        fresh = json.loads(json.dumps(summary.to_dict()))
        fresh["run"] = _strip_paths(fresh["run"])
        differences += _diff(fresh, json.loads(store.summary_path.read_text(encoding="utf-8")))
    return RecomputeResult(summary=summary, differences=differences)
