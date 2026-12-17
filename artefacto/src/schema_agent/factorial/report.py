"""Informe de estimación del diseño 2 × 2 (US2, FR-012, FR-013), calculado desde los registros sin llamar al modelo.

Efectos en EX de los turnos t ≥ 2 con *bootstrap* pareado por diálogo (10 000 remuestras, semilla 2026, como en 003):

- `agent` = A-min − A0 (flujo agéntico);
- `state_in_agent` = A-min-estado − A-min (estado dentro del agente; gobierna la regla de rescate);
- `state_single_call` = C-min − A0 (referencia, necesaria para la interacción; en la muestra de ajuste);
- `interaction` = diferencia de diferencias, remuestreando los cuatro brazos a la vez.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from schema_agent.data.schema import DbSchema
from schema_agent.factorial.contrast import INTERACTION, ContrastBootstrap
from schema_agent.factorial.corrections import correction_stats, ex_after_previous
from schema_agent.factorial.rescue import RescueRule
from schema_agent.gate.measures import TURN_GROUPS, Metric, by_dialogue, cost_per_turn, dialogue_ratio, paired, pct
from schema_agent.gate.report import RunData
from schema_agent.gate.stats import PairedBootstrap
from schema_agent.gate.tuning import TuningError, table_recall_from_records
from schema_agent.models import TurnRecord
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.state import StateTracker

A0, C, A, AS = "A0", "C-min", "A-min", "A-min-estado"
CONFIGS = (A0, C, A, AS)
AGENTIC = (A, AS)


class FactorialError(Exception):
    """Ejecuciones que no se pueden analizar juntas."""


@dataclass(frozen=True, slots=True)
class FactorialEstimate:
    runs: Mapping[str, str]
    sample: Mapping[str, Any]
    model: str
    metrics: Mapping[str, Any]
    effects: Mapping[str, Any]
    corrections: Mapping[str, Any]
    after_previous: Mapping[str, Any]
    g1b: Mapping[str, Any]
    provenance: Mapping[str, Any]
    rescue: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "runs": dict(self.runs),
            "sample": dict(self.sample),
            "model": self.model,
            "metrics": dict(self.metrics),
            "effects": dict(self.effects),
            "corrections": dict(self.corrections),
            "after_previous": dict(self.after_previous),
            "g1b": dict(self.g1b),
            "provenance": dict(self.provenance),
            "rescue": dict(self.rescue),
        }


def _r4(x: float) -> float:
    return round(x, 4)


def state_provenance(records: Sequence[TurnRecord], schema_of: Callable[[str], DbSchema], theta: int) -> dict[str, Any]:
    """Procedencia del estado: turnos cuyo estado registrado coincide con el que reproducen las reglas sobre los SQL
    finales del diálogo (004, SC-006; 005, FR-012)."""
    checked = matched = 0
    mismatches: list[dict[str, int]] = []
    for index, recs in by_dialogue(records).items():
        tracker = StateTracker(SqlElementExtractor(schema_of(recs[0].db_id)), theta)
        timeline = tracker.replay([r.output.sql for r in recs])
        for r in recs:
            checked += 1
            if timeline.states[r.turn - 1].to_dict() == r.output.details.get("state"):
                matched += 1
            else:
                mismatches.append({"dialogue_index": index, "turn": r.turn})
    return {
        "turns": checked,
        "matched": matched,
        "pct": _r4(100.0 * matched / checked) if checked else 100.0,
        "mismatches": mismatches,
    }


class FactorialEstimator:
    def __init__(
        self,
        schema_of: Callable[[str], DbSchema],
        theta: int,
        params_sha256: str,
        first_ex: Callable[[TurnRecord], bool],
        bootstrap: PairedBootstrap | None = None,
        contrast: ContrastBootstrap | None = None,
    ) -> None:
        """`theta` y `params_sha256`: los de config/estado.toml (la procedencia se reconstruye con ellos, así que las
        ejecuciones con estado deben haberlos usado). `first_ex(r)`: EX oficial del primer SQL del turno agéntico."""
        self._schema_of = schema_of
        self._theta = theta
        self._params_sha256 = params_sha256
        self._first_ex = first_ex
        self._bootstrap = bootstrap or PairedBootstrap()
        self._contrast = contrast or ContrastBootstrap()

    def validate(self, runs: Sequence[RunData]) -> None:
        if [r.run.config for r in runs] != list(CONFIGS):
            raise FactorialError(f"se esperan ejecuciones de {', '.join(CONFIGS)}, en ese orden")
        first = runs[0].run
        for data in runs:
            run = data.run
            if run.state != "completed":
                raise FactorialError(f"{run.run_id} no está completa (estado {run.state})")
            if run.sample.get("sha256") != first.sample.get("sha256"):
                raise FactorialError(f"{run.run_id} usa otra muestra")
            if run.model != first.model:
                raise FactorialError(f"{run.run_id} usa otro modelo ({run.model} ≠ {first.model})")
        for data in (runs[1], runs[3]):
            if data.run.params_sha256 != self._params_sha256:
                raise FactorialError(
                    f"{data.run.run_id} usa otros parámetros del estado que config/estado.toml"
                    f" ({data.run.params_sha256[:12]} ≠ {self._params_sha256[:12]})"
                )

    def _metrics(self, records: Sequence[TurnRecord]) -> dict[str, Any]:
        dialogues = by_dialogue(records).values()

        def p(metric: Metric, group: str | None = None) -> float:
            return _r4(pct(dialogue_ratio(recs, metric, group) for recs in dialogues))

        return {
            "dialogues": len(dialogues),
            "turns": len(records),
            "ex_t2_pct": p(Metric.EX),
            "qm_t2_pct": p(Metric.QM),
            "im_pct": p(Metric.IM),
            "ex_by_group_pct": {g: p(Metric.EX, g) for g in TURN_GROUPS},
            "cost_per_turn_usd": round(cost_per_turn(records), 8),
            "calls_per_turn": _r4(sum(len(r.output.llm_calls) for r in records) / len(records)) if records else 0.0,
        }

    def _provenance(self, records: Sequence[TurnRecord]) -> dict[str, Any]:
        return state_provenance(records, self._schema_of, self._theta)

    def estimate(self, runs: Sequence[RunData]) -> FactorialEstimate:
        self.validate(runs)
        records = {d.run.config: d.records for d in runs}
        grouped = {name: by_dialogue(records[name]) for name in CONFIGS}
        if len({frozenset(g) for g in grouped.values()}) != 1:
            raise FactorialError("las ejecuciones no tienen los mismos diálogos")

        def effect(a: str, b: str) -> dict[str, Any]:
            return self._bootstrap.interval(paired(grouped[a], grouped[b], Metric.EX)).to_dict()

        indices = sorted(grouped[A0])
        arms = [[dialogue_ratio(grouped[name][i], Metric.EX) for i in indices] for name in CONFIGS]
        state_in_agent = self._bootstrap.interval(paired(grouped[A], grouped[AS], Metric.EX))
        effects = {
            "agent": effect(A0, A),
            "state_in_agent": state_in_agent.to_dict(),
            "state_single_call": effect(A0, C),
            "interaction": self._contrast.interval(arms, INTERACTION).to_dict(),
        }
        after = {}
        for name in CONFIGS:
            after[name] = {
                k: {"hits": r.hits, "total": r.total, "pct": _r4(pct([r]))}
                for k, r in ex_after_previous(records[name]).items()
            }
        try:
            g1b = table_recall_from_records(records[AS], self._schema_of).to_dict()
        except TuningError as e:
            raise FactorialError(str(e)) from e
        first = runs[0].run
        return FactorialEstimate(
            runs={d.run.config: d.run.run_id for d in runs},
            sample=dict(first.sample),
            model=first.model,
            metrics={name: self._metrics(records[name]) for name in CONFIGS},
            effects=effects,
            corrections={name: correction_stats(records[name], self._first_ex).to_dict() for name in AGENTIC},
            after_previous=after,
            g1b=g1b,
            provenance=self._provenance(records[AS]),
            rescue=RescueRule().decide(state_in_agent).to_dict(),
        )


def summary_markdown(d: Mapping[str, Any]) -> str:
    """Resumen legible del informe (las cifras de la tesis salen del JSON, no de este texto)."""
    m, e = d["metrics"], d["effects"]
    lines = [
        "# Estimación del diseño 2 × 2 (004)",
        "",
        f"Muestra `{d['sample'].get('path')}` · modelo `{d['model']}` · ejecuciones: "
        + ", ".join(f"{k} `{v}`" for k, v in d["runs"].items()),
        "",
        "| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | EX t=2 | EX t=3 | EX t≥4 | USD/turno | llamadas/turno |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in CONFIGS:
        x, g = m[name], m[name]["ex_by_group_pct"]
        lines.append(
            f"| {name} | {x['ex_t2_pct']:.2f} | {x['qm_t2_pct']:.2f} | {x['im_pct']:.2f} | {g['2']:.2f} | "
            f"{g['3']:.2f} | {g['≥4']:.2f} | {x['cost_per_turn_usd']:.6f} | {x['calls_per_turn']:.2f} |"
        )
    lines += ["", "| Efecto (EX t ≥ 2, pp) | Diferencia | IC 95 % |", "|---|---|---|"]
    labels = {
        "agent": "Agente: A-min − A0",
        "state_in_agent": "Estado dentro del agente: A-min-estado − A-min",
        "state_single_call": "Estado en una llamada (referencia): C-min − A0",
        "interaction": "Interacción (diferencia de diferencias)",
    }
    for key, label in labels.items():
        x = e[key]
        lines.append(f"| {label} | {x['diff_pp']:+.2f} | [{x['low_pp']:+.2f}; {x['high_pp']:+.2f}] |")
    r = d["rescue"]
    lines += [
        "",
        f"Regla de rescate (≥ +{r['thresholds']['min_effect_pp']} pp y límite inferior > 0): "
        + ("**activar**" if r["activate"] else "**no activar**"),
        f"G1(b) de A-min-estado: {d['g1b']['pct']:.2f} % · procedencia del estado: {d['provenance']['pct']:.2f} %",
    ]
    for name in AGENTIC:
        c = d["corrections"][name]
        lines.append(
            f"Correcciones de {name}: {c['rate_pct']:.2f} % de los turnos; cambian el SQL {c['changed_pct']:.2f} %; "
            f"incorrecto→correcto {c['wrong_to_right']}, correcto→incorrecto {c['right_to_wrong']}"
        )
    return "\n".join(lines) + "\n"
