"""GateEvaluator y GateReport (T038; R7, R8, R11, R15; SC-003, SC-006–SC-011)."""

from __future__ import annotations

import copy
import dataclasses
from functools import partial
from pathlib import Path

import pytest

from schema_agent.configs.base import get_config
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.data.schema import get_schema
from schema_agent.gate.report import (
    Criterion,
    GateError,
    GateEvaluator,
    RunData,
    cost_verdict,
    effect_verdict,
    no_harm_verdict,
)
from schema_agent.gate.stats import Interval, PairedBootstrap
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import Dialogue
from schema_agent.runlog.store import RunStore
from schema_agent.state.params import StateParams

CONFIGS = ["A0", "B1-min", "B2-min", "C-min"]
PREREG = {"path": "specs/003-mvp-estado/preregistro.md", "sha256": "p" * 64, "commit": "abc1234"}


@pytest.fixture(scope="module")
def dialogues(sparc_root: Path) -> list[Dialogue]:
    ds = sample_dialogues(draw_sample("train", 40, 2026, sparc_root), sparc_root)
    return [d for d in ds if d.n_turns >= 3][:10]


def answers(dialogues: list[Dialogue], wrong_every: int) -> dict[str, str]:
    """Referencia salvo en un turno t ≥ 2 de cada `wrong_every` (0 = siempre la referencia)."""
    out = {}
    for d in dialogues:
        for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=True)):
            wrong = wrong_every and i >= 1 and (d.index + i) % wrong_every == 0
            out[q] = "SELECT count(*) FROM sqlite_master" if wrong else g
    return out


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory, dialogues: list[Dialogue], sparc_root: Path) -> dict[str, RunData]:
    """A0 falla en algunos turnos; las configuraciones con estado responden siempre con la referencia."""
    tmp = tmp_path_factory.mktemp("gate")
    out = {}
    for name in CONFIGS:
        client = FakeClient(model="simulado", answers=answers(dialogues, 2 if name == "A0" else 0))
        kwargs = {} if name == "A0" else {"schema_of": partial(get_schema, root=sparc_root)}
        config = get_config(name, client=client, **kwargs)
        store = RunStore(name, tmp / "runs", tmp / "res")
        run = new_run(name, config, client, {"path": "m.json", "sha256": "s"}, budget_usd=1.0)
        run.prereg = dict(PREREG)
        run_dialogues(config, dialogues, store, run, OfficialMetrics(sparc_root), sparc_root)
        out[name] = RunData(store.read_run(), tuple(store.read_turns()))
    return out


@pytest.fixture
def evaluator(sparc_root: Path) -> GateEvaluator:
    return GateEvaluator(partial(get_schema, root=sparc_root), StateParams.load().theta, PairedBootstrap(resamples=300))


class TestVerdicts:
    def test_effect(self) -> None:
        assert effect_verdict(Interval(3.0, 0.1, 6.0, 1.5, 100))
        assert not effect_verdict(Interval(2.9, 0.1, 6.0, 1.5, 100))  # por debajo de +3 pp
        assert not effect_verdict(Interval(4.0, 0.0, 8.0, 2.0, 100))  # el intervalo no excluye el 0

    def test_no_harm(self) -> None:
        assert no_harm_verdict(-1.0, {"2": -3.0, "3": 0.0, "≥4": 5.0})
        assert not no_harm_verdict(-1.1, {"2": 0.0})
        assert not no_harm_verdict(0.0, {"2": 0.0, "≥4": -3.1})

    def test_cost(self) -> None:
        assert cost_verdict(a0=1.0, b2=1.2, c=1.1)
        assert not cost_verdict(a0=1.0, b2=1.05, c=1.06)  # C-min más caro que B2-min
        assert not cost_verdict(a0=1.0, b2=1.3, c=1.11)  # más de un 10 % sobre A0


class TestEvaluate:
    def test_report_structure_and_pass(
        self, evaluator: GateEvaluator, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        report = evaluator.evaluate(runs, dialogues)
        d = report.to_dict()
        assert set(d) >= {"runs", "prereg", "provenance", "g1", "g2", "g3", "g4", "gate", "failed", "secondary"}
        assert d["runs"] == {name: runs[name].run.run_id for name in CONFIGS}
        assert d["prereg"] == PREREG
        assert d["g1"]["a"]["pct"] == 100.0
        assert d["g1"]["b"]["pct"] >= 95.0
        assert {"coverage", "recovery"} <= set(d["g1"]["predicted"]["B2-min"])
        assert d["g2"]["interval"]["diff_pp"] > 3.0 and d["g2"]["passed"] is True
        assert set(d["g3"]["by_turn_group"]) == {"2", "3", "≥4"}
        assert {"a0", "b2", "c", "c_vs_a0_pct"} <= set(d["g4"]["cost_per_turn_usd"])
        assert d["provenance"]["pct"] == 100.0  # estado reconstruido = estado registrado (SC-003)
        # secundarios: B2−A0, C−B2 y B2−B1 con QM, IM y EX, sin veredicto
        assert set(d["secondary"]) == {"B2-min − A0", "C-min − B2-min", "B2-min − B1-min"}
        for comp in d["secondary"].values():
            assert set(comp) == {"qm", "im", "ex"} and "passed" not in comp
        assert report.gate == ("passed" if not report.failed else "failed")
        assert all(c in Criterion for c in report.failed)

    def test_failed_names_the_criterion(
        self, evaluator: GateEvaluator, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        worse = dict(runs)
        c = runs["C-min"]
        worse["C-min"] = RunData(c.run, tuple(dataclasses.replace(r, ex=0, qm=0) for r in c.records))
        report = evaluator.evaluate(worse, dialogues)
        assert report.gate == "failed"
        assert Criterion.G2 in report.failed and Criterion.G3 in report.failed

    def test_tampered_state_breaks_provenance(
        self, evaluator: GateEvaluator, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        b2 = runs["B2-min"]
        recs = list(b2.records)
        i = next(k for k, r in enumerate(recs) if r.turn == 2)
        out = copy.deepcopy(recs[i].output)
        out.details["state"]["items"] = []
        recs[i] = dataclasses.replace(recs[i], output=out)
        report = evaluator.evaluate({**runs, "B2-min": RunData(b2.run, tuple(recs))}, dialogues)
        assert report.to_dict()["provenance"]["pct"] < 100.0
        assert Criterion.PROVENANCE in report.failed

    @pytest.mark.parametrize(
        "field,value",
        [("sample", {"path": "otra.json", "sha256": "t"}), ("model", "otro"), ("prereg", {}), ("state", "running")],
    )
    def test_inconsistent_runs_rejected(
        self,
        evaluator: GateEvaluator,
        runs: dict[str, RunData],
        dialogues: list[Dialogue],
        field: str,
        value: object,
    ) -> None:
        c = runs["C-min"]
        changed = {**runs, "C-min": RunData(dataclasses.replace(c.run, **{field: value}), c.records)}
        with pytest.raises(GateError):
            evaluator.evaluate(changed, dialogues)

    def test_missing_configuration_rejected(
        self, evaluator: GateEvaluator, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        with pytest.raises(GateError, match="B1-min"):
            evaluator.evaluate({k: v for k, v in runs.items() if k != "B1-min"}, dialogues)

    def test_robustness_reported_without_verdict(
        self, evaluator: GateEvaluator, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        d = evaluator.evaluate(runs, dialogues, robustness=runs).to_dict()
        assert "g2" in d["robustness"] and "passed" not in d["robustness"]["g2"]


class TestParamsConsistency:
    """Revisión de T043, hallazgo 2: θ y la huella de los parámetros deben ser los de las ejecuciones."""

    def test_expected_params_hash_enforced(
        self, sparc_root: Path, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        params = StateParams.load()
        schema_of = partial(get_schema, root=sparc_root)
        ok = GateEvaluator(schema_of, params.theta, PairedBootstrap(resamples=50), params_sha256=params.sha256)
        assert ok.evaluate(runs, dialogues).to_dict()["params_sha256"] == params.sha256
        other = GateEvaluator(schema_of, params.theta, PairedBootstrap(resamples=50), params_sha256="0" * 64)
        with pytest.raises(GateError, match="parámetros"):
            other.evaluate(runs, dialogues)

    def test_robustness_runs_must_share_params(
        self, evaluator: GateEvaluator, runs: dict[str, RunData], dialogues: list[Dialogue]
    ) -> None:
        changed = {
            name: RunData(dataclasses.replace(rd.run, params_sha256="1" * 64) if name != "A0" else rd.run, rd.records)
            for name, rd in runs.items()
        }
        with pytest.raises(GateError, match="parámetros"):
            evaluator.evaluate(runs, dialogues, robustness=changed)
