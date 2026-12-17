"""Informe de ajuste por nivel de ampliación (005, US2; FR-008–FR-010), calculado desde los registros sin modelo.

Reutiliza el informe 2 × 2 de 004 (`FactorialEstimator`, inyectado) para EX, QM, IM, coste, correcciones, G1(b) y
procedencia, y añade lo propio del sprint: *tokens* de entrada por turno, turnos cuyo SQL usa una tabla de distracción,
la razón de *tokens* de A-min-estado frente a A-min con ΔEX t ≥ 2 en el mismo remuestreo y la decisión de FR-010.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from schema_agent.data.schema import DbSchema
from schema_agent.gate.report import RunData
from schema_agent.gate.stats import DEFAULT_RESAMPLES, DEFAULT_SEED
from schema_agent.gate.tuning import MIN_TABLE_RECALL_PCT
from schema_agent.harness.runner import public_data
from schema_agent.models import TurnRecord
from schema_agent.scale.enlarge import SEP
from schema_agent.scale.ratio import TokenRatioBootstrap, turn_input_tokens

A0, C, A, AS = "A0", "C-min", "A-min", "A-min-estado"
CONFIGS = (A0, C, A, AS)


class ScaleError(Exception):
    """Ejecuciones que no se pueden analizar juntas en un nivel."""


@dataclass(frozen=True, slots=True)
class ScaleEstimate:
    level: str
    data: Mapping[str, str]
    runs: Mapping[str, str]
    sample: Mapping[str, Any]
    model: str
    metrics: Mapping[str, Any]
    token_ratio: Mapping[str, Any]
    factorial: Mapping[str, Any]  # efectos, correcciones, EX tras turno anterior, G1(b) y procedencia (004)
    fr010: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "data": dict(self.data),
            "runs": dict(self.runs),
            "sample": dict(self.sample),
            "model": self.model,
            "metrics": dict(self.metrics),
            "token_ratio": dict(self.token_ratio),
            "factorial": dict(self.factorial),
            "fr010": dict(self.fr010),
        }


class ScaleEstimator:
    def __init__(
        self,
        factorial: Callable[[Sequence[RunData]], Mapping[str, Any]],
        schema_of: Callable[[str], DbSchema],
        resamples: int = DEFAULT_RESAMPLES,
        seed: int = DEFAULT_SEED,
    ) -> None:
        """`factorial(runs)`: el informe 2 × 2 de 004 como diccionario; `schema_of`: esquema en la raíz del nivel."""
        self._factorial = factorial
        self._schema_of = schema_of
        self._ratio = TokenRatioBootstrap(resamples, seed)
        self._patterns: dict[str, re.Pattern[str] | None] = {}

    def validate(self, level: str, runs: Sequence[RunData]) -> None:
        if [r.run.config for r in runs] != list(CONFIGS):
            raise ScaleError(f"se esperan ejecuciones de {', '.join(CONFIGS)}, en ese orden")
        for r in runs:
            if r.run.data.get("level") != level:
                raise ScaleError(f"{r.run.run_id} no es del nivel {level} (registra {r.run.data.get('level')!r})")
        if len({r.run.data.get("tables_sha256") for r in runs}) != 1:
            raise ScaleError("las ejecuciones usan raíces de datos distintas (huella de tables.json)")

    def _distractors(self, db_id: str) -> re.Pattern[str] | None:
        if db_id not in self._patterns:
            names = [t for t in self._schema_of(db_id).tables if SEP in t]
            alt = "|".join(re.escape(t) for t in sorted(names, key=len, reverse=True))
            self._patterns[db_id] = re.compile(rf"(?<![\w]){'(?:' + alt + ')'}(?![\w])") if names else None
        return self._patterns[db_id]

    def _uses_distractor(self, r: TurnRecord) -> bool:
        pattern = self._distractors(r.db_id)
        return bool(pattern and pattern.search(r.output.sql.lower()))

    def estimate(self, level: str, runs: Sequence[RunData]) -> ScaleEstimate:
        self.validate(level, runs)
        f = self._factorial(runs)
        records = {r.run.config: r.records for r in runs}
        metrics = {}
        for name in CONFIGS:
            recs = records[name]
            metrics[name] = {
                **f["metrics"][name],
                "input_tokens_per_turn": round(sum(turn_input_tokens(r) for r in recs) / len(recs), 4) if recs else 0.0,
                "distractor_turns": sum(self._uses_distractor(r) for r in recs),
            }
        try:
            ratio = self._ratio.estimate(records[A], records[AS])
        except ValueError as e:
            raise ScaleError(str(e)) from e
        g1b = float(f["g1b"]["pct"])
        first = runs[0].run
        return ScaleEstimate(
            level=level,
            data=public_data(first.data),
            runs={r.run.config: r.run.run_id for r in runs},
            sample=dict(first.sample),
            model=first.model,
            metrics=metrics,
            token_ratio=ratio.to_dict(),
            factorial={k: f[k] for k in ("effects", "corrections", "after_previous", "g1b", "provenance")},
            fr010={"threshold_pct": MIN_TABLE_RECALL_PCT, "g1b_pct": g1b, "iterate": g1b < MIN_TABLE_RECALL_PCT},
        )


def summary_markdown(d: Mapping[str, Any]) -> str:
    """Resumen legible del informe (las cifras de la tesis salen del JSON, no de este texto)."""
    m, t = d["metrics"], d["token_ratio"]
    lines = [
        f"# Ajuste por nivel de ampliación (005): {d['level']}",
        "",
        f"Muestra `{d['sample'].get('path')}` · modelo `{d['model']}` · ejecuciones: "
        + ", ".join(f"{k} `{v}`" for k, v in d["runs"].items()),
        "",
        "| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | tokens de entrada/turno | USD/turno | llamadas/turno "
        "| turnos con distracción |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in CONFIGS:
        x = m[name]
        lines.append(
            f"| {name} | {x['ex_t2_pct']:.2f} | {x['qm_t2_pct']:.2f} | {x['im_pct']:.2f} | "
            f"{x['input_tokens_per_turn']:.1f} | {x['cost_per_turn_usd']:.6f} | {x['calls_per_turn']:.2f} | "
            f"{x['distractor_turns']} |"
        )
    ex = t["ex"]
    g = d["factorial"]
    lines += [
        "",
        f"Razón de tokens (A-min-estado / A-min): {t['ratio']:.4f} [IC 95 %: {t['ratio_low']:.4f}; "
        f"{t['ratio_high']:.4f}] · reducción {t['reduction_pct']:.2f} %",
        f"ΔEX t ≥ 2 (A-min-estado − A-min): {ex['diff_pp']:+.2f} pp [{ex['low_pp']:+.2f}; {ex['high_pp']:+.2f}]",
        f"G1(b) de A-min-estado: {g['g1b']['pct']:.2f} % · procedencia del estado: {g['provenance']['pct']:.2f} % · "
        f"FR-010: {'iteración autorizada' if d['fr010']['iterate'] else 'candidatos léxicos se mantienen'}",
    ]
    return "\n".join(lines) + "\n"
