"""Compuerta de S2 (SC-003, SC-006–SC-011; R7, R8, R11, R15): `GateEvaluator` → `GateReport`, sin llamar al modelo.

Compone `MechanismCheck` (G1), `PairedBootstrap` (G2 y secundarios) y las medidas por diálogo. Todos los criterios deben
superarse en la muestra de confirmación:

- **G1** (a) corrección del estado con el SQL de referencia = 100 %; (b) subesquema registrado de C-min con todas las
  tablas necesarias en ≥ 95 % de los turnos t ≥ 2. Con el historial predicho se reportan cobertura y margen.
- **G2** EX(C-min) − EX(A0) en t ≥ 2 ≥ +3 pp y su intervalo al 95 % excluye el 0.
- **G3** IM(C-min) − IM(A0) ≥ −1 pp y, en cada grupo de turno (2, 3, ≥ 4), EX(C-min) − EX(A0) ≥ −3 pp.
- **G4** coste medio por turno de C-min ≤ B2-min y ≤ 1,10 × A0.
- **Procedencia** (SC-003, R15): el estado registrado en cada turno de B2-min y C-min coincide con el reconstruido desde
  el SQL predicho registrado (100 %).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from schema_agent.data.schema import DbSchema
from schema_agent.gate.g1 import MechanismCheck
from schema_agent.gate.measures import TURN_GROUPS, Metric, by_dialogue, cost_per_turn, dialogue_ratio, paired, pct
from schema_agent.gate.stats import Interval, PairedBootstrap
from schema_agent.gate.tuning import MIN_TABLE_RECALL_PCT, table_recall_from_records
from schema_agent.models import Dialogue, Run, TurnRecord
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.state import StateTracker

A0, B1, B2, C = "A0", "B1-min", "B2-min", "C-min"
CONFIGS = (A0, B1, B2, C)
MEMORY_CONFIGS = (B2, C)  # registran el estado completo en `details` (B1-min solo el bloque)

MIN_EFFECT_PP = 3.0
MAX_IM_LOSS_PP = 1.0
MAX_GROUP_LOSS_PP = 3.0
MAX_COST_RATIO = 1.10
_EPS = 1e-9

SECONDARY = (("B2-min − A0", A0, B2), ("C-min − B2-min", B2, C), ("B2-min − B1-min", B1, B2))


class GateError(Exception):
    """Ejecuciones que no se pueden evaluar juntas."""


class Criterion(StrEnum):
    G1A = "G1(a)"
    G1B = "G1(b)"
    G2 = "G2"
    G3 = "G3"
    G4 = "G4"
    PROVENANCE = "procedencia"


@dataclass(frozen=True, slots=True)
class RunData:
    run: Run
    records: tuple[TurnRecord, ...]


def effect_verdict(interval: Interval) -> bool:
    return interval.diff_pp >= MIN_EFFECT_PP - _EPS and interval.excludes_zero


def no_harm_verdict(im_diff_pp: float, group_diffs_pp: Mapping[str, float]) -> bool:
    return im_diff_pp >= -MAX_IM_LOSS_PP - _EPS and all(d >= -MAX_GROUP_LOSS_PP - _EPS for d in group_diffs_pp.values())


def cost_verdict(a0: float, b2: float, c: float) -> bool:
    return c <= b2 + _EPS and c <= MAX_COST_RATIO * a0 + _EPS


@dataclass(frozen=True, slots=True)
class GateReport:
    runs: Mapping[str, str]
    sample: Mapping[str, Any]
    model: str
    params_sha256: str
    prereg: Mapping[str, str] | None
    provenance: Mapping[str, Any]
    g1: Mapping[str, Any]
    g2: Mapping[str, Any]
    g3: Mapping[str, Any]
    g4: Mapping[str, Any]
    secondary: Mapping[str, Any]
    failed: tuple[Criterion, ...]
    robustness: Mapping[str, Any] | None = field(default=None)

    @property
    def gate(self) -> str:
        return "failed" if self.failed else "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "runs": dict(self.runs),
            "sample": dict(self.sample),
            "model": self.model,
            "params_sha256": self.params_sha256,
            "prereg": dict(self.prereg) if self.prereg else None,
            "decision_valid": bool(self.prereg),
            "gate": self.gate,
            "failed": [c.value for c in self.failed],
            "provenance": dict(self.provenance),
            "g1": dict(self.g1),
            "g2": dict(self.g2),
            "g3": dict(self.g3),
            "g4": dict(self.g4),
            "secondary": dict(self.secondary),
            "robustness": dict(self.robustness) if self.robustness is not None else None,
        }


def _strip_verdicts(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {k: _strip_verdicts(v) for k, v in obj.items() if k not in ("passed", "threshold_pct", "min_pct")}
    return obj


class GateEvaluator:
    def __init__(
        self,
        schema_of: Callable[[str], DbSchema],
        theta: int,
        bootstrap: PairedBootstrap | None = None,
        params_sha256: str | None = None,
    ) -> None:
        """`theta` y `params_sha256` deben ser los de `config/estado.toml` con que se hicieron las ejecuciones; si se
        da la huella, se exige a todas las ejecuciones con estado (revisión de T043)."""
        self._params_sha256 = params_sha256
        self._schema_of = schema_of
        self._theta = theta
        self._bootstrap = bootstrap or PairedBootstrap()
        self._check = MechanismCheck(schema_of, theta)

    # --- validación -----------------------------------------------------------------------------------------------

    @staticmethod
    def _validate(runs: Mapping[str, RunData], same_model: bool = True) -> None:
        missing = [c for c in CONFIGS if c not in runs]
        if missing:
            raise GateError(f"faltan ejecuciones de {', '.join(missing)}")
        for name in CONFIGS:
            run = runs[name].run
            if run.config != name:
                raise GateError(f"{run.run_id} es de {run.config}, no de {name}")
            if run.state != "completed":
                raise GateError(f"{run.run_id} no está completa (estado {run.state})")
        first = runs[A0].run
        for name in CONFIGS[1:]:
            run = runs[name].run
            if run.sample.get("sha256") != first.sample.get("sha256"):
                raise GateError(f"{run.run_id} usa otra muestra")
            if same_model and run.model != first.model:
                raise GateError(f"{run.run_id} usa otro modelo ({run.model} ≠ {first.model})")
            if run.prereg != first.prereg:
                raise GateError(f"{run.run_id} tiene otro registro previo")
        hashes = {runs[n].run.params_sha256 for n in (B1, B2, C)}
        if len(hashes) != 1:
            raise GateError("las configuraciones con estado usan distintos parámetros (config/estado.toml)")

    def _check_params(self, runs: Mapping[str, RunData], reference: str) -> None:
        actual = runs[C].run.params_sha256
        if actual != reference:
            raise GateError(f"las ejecuciones usan otros parámetros del estado ({actual[:12]} ≠ {reference[:12]})")

    # --- criterios ------------------------------------------------------------------------------------------------

    def _provenance(self, runs: Mapping[str, RunData]) -> dict[str, Any]:
        checked = matched = 0
        mismatches: list[dict[str, Any]] = []
        for name in MEMORY_CONFIGS:
            for index, recs in by_dialogue(runs[name].records).items():
                tracker = StateTracker(SqlElementExtractor(self._schema_of(recs[0].db_id)), self._theta)
                timeline = tracker.replay([r.output.sql for r in recs])
                for r in recs:
                    checked += 1
                    if timeline.states[r.turn - 1].to_dict() == r.output.details.get("state"):
                        matched += 1
                    else:
                        mismatches.append({"config": name, "dialogue_index": index, "turn": r.turn})
        return {
            "turns": checked,
            "matched": matched,
            "pct": round(100.0 * matched / checked, 4) if checked else 100.0,
            "mismatches": mismatches,
        }

    def _g1(self, runs: Mapping[str, RunData], dialogues: Sequence[Dialogue], verdicts: bool) -> dict[str, Any]:
        by_index = {d.index: d for d in dialogues}
        predicted = {}
        for name in MEMORY_CONFIGS:
            pairs = [(by_index[i], [r.output.sql for r in recs]) for i, recs in by_dialogue(runs[name].records).items()]
            cov = self._check.coverage(pairs)
            predicted[name] = {
                "coverage": {"inherited": cov.inherited, "covered": cov.covered, "pct": round(cov.pct, 4)},
                "recovery": {"turns": cov.recovery_turns, "elements": cov.recovery_elements},
            }
        b = table_recall_from_records(runs[C].records, self._schema_of)
        out: dict[str, Any] = {
            "b": {**b.to_dict(), "min_pct": MIN_TABLE_RECALL_PCT, "passed": b.pct >= MIN_TABLE_RECALL_PCT},
            "predicted": predicted,
        }
        if verdicts:
            a = self._check.correctness(dialogues)
            out["a"] = {**a.to_dict(), "threshold_pct": 100.0, "passed": a.pct == 100.0}
        return out

    def _comparison(self, a: Mapping[int, list[TurnRecord]], b: Mapping[int, list[TurnRecord]]) -> dict[str, Any]:
        out = {}
        for metric in (Metric.QM, Metric.IM, Metric.EX):
            pairs = paired(a, b, metric)
            out[metric.value] = {
                "a_pct": round(pct(x for x, _ in pairs), 4),
                "b_pct": round(pct(y for _, y in pairs), 4),
                **self._bootstrap.interval(pairs).to_dict(),
            }
        return out

    def _evaluate(
        self, runs: Mapping[str, RunData], dialogues: Sequence[Dialogue], verdicts: bool
    ) -> tuple[dict[str, Any], list[Criterion]]:
        recs = {name: by_dialogue(runs[name].records) for name in CONFIGS}
        sample_indices = {d.index for d in dialogues}
        for name in CONFIGS:
            if set(recs[name]) != sample_indices:
                raise GateError(f"{runs[name].run.run_id} no cubre exactamente los diálogos de la muestra")
        failed: list[Criterion] = []

        g1 = self._g1(runs, dialogues, verdicts)
        if verdicts and not g1["a"]["passed"]:
            failed.append(Criterion.G1A)
        if not g1["b"]["passed"]:
            failed.append(Criterion.G1B)

        ex_pairs = paired(recs[A0], recs[C], Metric.EX)
        interval = self._bootstrap.interval(ex_pairs)
        g2 = {
            "a0_pct": round(pct(x for x, _ in ex_pairs), 4),
            "cmin_pct": round(pct(y for _, y in ex_pairs), 4),
            "interval": interval.to_dict(),
            "min_effect_pp": MIN_EFFECT_PP,
            "passed": effect_verdict(interval),
        }
        if not g2["passed"]:
            failed.append(Criterion.G2)

        im_a0 = pct(dialogue_ratio(r, Metric.IM) for r in recs[A0].values())
        im_c = pct(dialogue_ratio(r, Metric.IM) for r in recs[C].values())
        groups: dict[str, dict[str, Any]] = {}
        for g in TURN_GROUPS:
            ea = pct(dialogue_ratio(r, Metric.EX, g) for r in recs[A0].values())
            ec = pct(dialogue_ratio(r, Metric.EX, g) for r in recs[C].values())
            n = sum(dialogue_ratio(r, Metric.EX, g).total for r in recs[C].values())
            groups[g] = {"a0_pct": round(ea, 4), "cmin_pct": round(ec, 4), "diff_pp": round(ec - ea, 4), "turns": n}
        g3 = {
            "im": {"a0_pct": round(im_a0, 4), "cmin_pct": round(im_c, 4), "diff_pp": round(im_c - im_a0, 4)},
            "by_turn_group": groups,
            "max_im_loss_pp": MAX_IM_LOSS_PP,
            "max_group_loss_pp": MAX_GROUP_LOSS_PP,
            "passed": no_harm_verdict(im_c - im_a0, {g: v["diff_pp"] for g, v in groups.items() if v["turns"]}),
        }
        if not g3["passed"]:
            failed.append(Criterion.G3)

        costs = {name: cost_per_turn(runs[name].records) for name in (A0, B2, C)}
        g4 = {
            "cost_per_turn_usd": {
                "a0": costs[A0],
                "b2": costs[B2],
                "c": costs[C],
                "c_vs_a0_pct": round(100.0 * (costs[C] / costs[A0] - 1), 4) if costs[A0] else None,
            },
            "max_ratio_vs_a0": MAX_COST_RATIO,
            "passed": cost_verdict(costs[A0], costs[B2], costs[C]),
        }
        if not g4["passed"]:
            failed.append(Criterion.G4)

        provenance = self._provenance(runs)
        if provenance["pct"] < 100.0:
            failed.append(Criterion.PROVENANCE)

        secondary = {label: self._comparison(recs[a], recs[b]) for label, a, b in SECONDARY}
        body = {"provenance": provenance, "g1": g1, "g2": g2, "g3": g3, "g4": g4, "secondary": secondary}
        return body, failed

    def evaluate(
        self,
        runs: Mapping[str, RunData],
        dialogues: Sequence[Dialogue],
        robustness: Mapping[str, RunData] | None = None,
    ) -> GateReport:
        self._validate(runs)
        params_sha256 = self._params_sha256 or runs[C].run.params_sha256
        self._check_params(runs, params_sha256)
        body, failed = self._evaluate(runs, dialogues, verdicts=True)
        robust = None
        if robustness is not None:
            self._validate(robustness)
            self._check_params(robustness, params_sha256)
            if robustness[A0].run.prereg != runs[A0].run.prereg:
                raise GateError("las ejecuciones de robustez tienen otro registro previo")
            if robustness[A0].run.sample.get("sha256") != runs[A0].run.sample.get("sha256"):
                raise GateError("las ejecuciones de robustez usan otra muestra")
            rbody, _ = self._evaluate(robustness, dialogues, verdicts=False)
            robust = {
                "runs": {n: robustness[n].run.run_id for n in CONFIGS},
                "model": robustness[A0].run.model,
                **_strip_verdicts(rbody),
            }
        first = runs[A0].run
        return GateReport(
            runs={n: runs[n].run.run_id for n in CONFIGS},
            sample=dict(first.sample),
            model=first.model,
            params_sha256=params_sha256,
            prereg=dict(first.prereg) or None,
            provenance=body["provenance"],
            g1=body["g1"],
            g2=body["g2"],
            g3=body["g3"],
            g4=body["g4"],
            secondary=body["secondary"],
            failed=tuple(failed),
            robustness=robust,
        )
