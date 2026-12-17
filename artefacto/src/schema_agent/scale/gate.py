"""Compuerta de eficiencia de 005 en n100 (FR-012–FR-014; data-model.md, «Preregistro y EfficiencyGateReport»).

Criterios del registro previo, sin segunda ronda: límite superior del IC 95 % de la razón de *tokens* de entrada por
turno (A-min-estado / A-min) < 1 − reducción mínima (0,70); límite inferior del IC de ΔEX t ≥ 2 > −δ (−2 pp); G1(b) de
A-min-estado ≥ 95 %; procedencia del estado = 100 %. Los bordes fallan en los dos primeros (desigualdad estricta).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from schema_agent.gate.report import RunData
from schema_agent.gate.stats import DEFAULT_RESAMPLES, DEFAULT_SEED
from schema_agent.harness.runner import public_data
from schema_agent.models import TurnRecord
from schema_agent.scale.ratio import TokenRatioBootstrap

A, AS = "A-min", "A-min-estado"
LEVEL = "n100"

Verdict = Literal["pass", "fail"]


class EfficiencyError(Exception):
    """Ejecuciones o registro previo que no permiten aplicar la compuerta."""


@dataclass(frozen=True, slots=True)
class Criterion:
    name: str
    value: float
    op: str  # "<", ">", ">="
    threshold: float
    passed: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": round(self.value, 6),
            "op": self.op,
            "threshold": self.threshold,
            "passed": self.passed,
        }


@dataclass(frozen=True, slots=True)
class EfficiencyThresholds:
    min_reduction: float = 0.30
    delta_pp: float = 2.0
    min_recall_pct: float = 95.0
    min_provenance_pct: float = 100.0

    @property
    def max_ratio_high(self) -> float:
        return round(1.0 - self.min_reduction, 10)

    def decide(
        self, ratio_high: float, ex_low_pp: float, recall_pct: float, provenance_pct: float
    ) -> tuple[Criterion, ...]:
        return (
            Criterion("token_ratio_high", ratio_high, "<", self.max_ratio_high, ratio_high < self.max_ratio_high),
            Criterion("ex_t2_low_pp", ex_low_pp, ">", -self.delta_pp, ex_low_pp > -self.delta_pp),
            Criterion("g1b_pct", recall_pct, ">=", self.min_recall_pct, recall_pct >= self.min_recall_pct),
            Criterion(
                "provenance_pct",
                provenance_pct,
                ">=",
                self.min_provenance_pct,
                provenance_pct >= self.min_provenance_pct,
            ),
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "min_reduction": self.min_reduction,
            "delta_pp": self.delta_pp,
            "min_recall_pct": self.min_recall_pct,
            "min_provenance_pct": self.min_provenance_pct,
        }


@dataclass(frozen=True, slots=True)
class EfficiencyGateReport:
    level: str
    runs: Mapping[str, str]
    sample: Mapping[str, Any]
    model: str
    data: Mapping[str, str]
    prereg: Mapping[str, str]
    thresholds: EfficiencyThresholds
    token_ratio: Mapping[str, Any]
    criteria: tuple[Criterion, ...]

    @property
    def verdict(self) -> Verdict:
        return "pass" if all(c.passed for c in self.criteria) else "fail"

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "runs": dict(self.runs),
            "sample": dict(self.sample),
            "model": self.model,
            "data": dict(self.data),
            "prereg": dict(self.prereg),
            "thresholds": self.thresholds.to_dict(),
            "token_ratio": dict(self.token_ratio),
            "criteria": [c.to_dict() for c in self.criteria],
            "verdict": self.verdict,
        }


class EfficiencyGate:
    def __init__(
        self,
        recall: Callable[[Sequence[TurnRecord]], float],
        provenance: Callable[[Sequence[TurnRecord]], float],
        thresholds: EfficiencyThresholds | None = None,
        resamples: int = DEFAULT_RESAMPLES,
        seed: int = DEFAULT_SEED,
    ) -> None:
        """`recall(records)`: G1(b) de A-min-estado en %; `provenance(records)`: turnos cuyo estado registrado coincide
        con el que reproducen las reglas, en %."""
        self._recall = recall
        self._provenance = provenance
        self.thresholds = thresholds or EfficiencyThresholds()
        self._ratio = TokenRatioBootstrap(resamples, seed)

    @staticmethod
    def validate(runs: Sequence[RunData], prereg: Mapping[str, str], level: str = LEVEL) -> None:
        if not prereg:
            raise EfficiencyError("la compuerta exige el registro previo (--prereg)")
        if [r.run.config for r in runs] != [A, AS]:
            raise EfficiencyError(f"se esperan ejecuciones de {A} y {AS}, en ese orden")
        first = runs[0].run
        for r in (d.run for d in runs):
            if r.state != "completed":
                raise EfficiencyError(f"{r.run_id} no está completa (estado {r.state})")
            if r.data.get("level") != level:
                raise EfficiencyError(f"{r.run_id} no es del nivel {level} (registra {r.data.get('level')!r})")
            if r.data.get("tables_sha256") != first.data.get("tables_sha256"):
                raise EfficiencyError(f"{r.run_id} usa otra raíz de datos")
            if r.sample.get("sha256") != first.sample.get("sha256"):
                raise EfficiencyError(f"{r.run_id} usa otra muestra")
            if r.model != first.model:
                raise EfficiencyError(f"{r.run_id} usa otro modelo ({r.model} ≠ {first.model})")
            if not r.prereg:
                raise EfficiencyError(f"{r.run_id} se ejecutó sin registro previo")
            if (r.prereg.get("path"), r.prereg.get("sha256")) != (prereg.get("path"), prereg.get("sha256")):
                raise EfficiencyError(f"{r.run_id} se ejecutó con otro registro previo o con una versión distinta")

    def evaluate(self, runs: Sequence[RunData], prereg: Mapping[str, str], level: str = LEVEL) -> EfficiencyGateReport:
        self.validate(runs, prereg, level)
        a, b = runs[0].records, runs[1].records
        try:
            est = self._ratio.estimate(a, b)
        except ValueError as e:
            raise EfficiencyError(str(e)) from e
        criteria = self.thresholds.decide(
            ratio_high=est.ratio_high,
            ex_low_pp=est.ex.low_pp,
            recall_pct=float(self._recall(b)),
            provenance_pct=float(self._provenance(b)),
        )
        first = runs[0].run
        return EfficiencyGateReport(
            level=level,
            runs={d.run.config: d.run.run_id for d in runs},
            sample=dict(first.sample),
            model=first.model,
            data=public_data(first.data),
            prereg=dict(prereg),
            thresholds=self.thresholds,
            token_ratio=est.to_dict(),
            criteria=criteria,
        )


def summary_markdown(d: Mapping[str, Any]) -> str:
    """Resumen legible del informe (las cifras de la tesis salen del JSON, no de este texto)."""
    names = {
        "token_ratio_high": "Límite superior de la razón de tokens",
        "ex_t2_low_pp": "Límite inferior de ΔEX t ≥ 2 (pp)",
        "g1b_pct": "G1(b) de A-min-estado (%)",
        "provenance_pct": "Procedencia del estado (%)",
    }
    t = d["token_ratio"]
    lines = [
        f"# Compuerta de eficiencia (005): {d['level']}",
        "",
        f"Muestra `{d['sample'].get('path')}` · modelo `{d['model']}` · registro previo `{d['prereg'].get('path')}` "
        f"(commit {str(d['prereg'].get('commit', ''))[:12]})",
        "",
        f"Razón de tokens {t['ratio']:.4f} [IC 95 %: {t['ratio_low']:.4f}; {t['ratio_high']:.4f}] · "
        f"ΔEX t ≥ 2 {t['ex']['diff_pp']:+.2f} pp [{t['ex']['low_pp']:+.2f}; {t['ex']['high_pp']:+.2f}]",
        "",
        "| Criterio | Valor | Condición | Resultado |",
        "|---|---|---|---|",
    ]
    for c in d["criteria"]:
        mark = "cumple" if c["passed"] else "no cumple"
        lines.append(f"| {names.get(c['name'], c['name'])} | {c['value']:.4f} | {c['op']} {c['threshold']} | {mark} |")
    lines += ["", f"Veredicto: **{d['verdict']}** (sin segunda ronda)", ""]
    return "\n".join(lines)
