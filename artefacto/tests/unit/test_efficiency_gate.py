"""T033 (005, FR-012–FR-014): compuerta de eficiencia en n100 con los criterios del registro previo.

Pasa solo si r_sup < 1 − reducción (0,70), ΔEX_inf > −δ (−2 pp), G1(b) ≥ 95 % y procedencia del estado = 100 %; en los
bordes (r_sup = 0,70; ΔEX_inf = −2,0) falla. Las ejecuciones deben ser A-min y A-min-estado completas, del nivel n100,
con la misma muestra, modelo y raíz, y registradas con el mismo registro previo que se presenta a la compuerta.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from schema_agent import cli
from schema_agent.gate.report import RunData
from schema_agent.models import ConfigOutput, Execution, LLMCall, Run, TurnRecord
from schema_agent.scale.gate import EfficiencyError, EfficiencyGate, EfficiencyThresholds

PREREG = {"path": "artefacto/specs/005-esquemas-grandes/preregistro.md", "sha256": "f" * 64, "commit": "c" * 40}


def rec(dialogue: int, turn: int, tokens: int, ex: int) -> TurnRecord:
    call = LLMCall(model="m", model_version="v", input_tokens=tokens, output_tokens=5, latency_s=0.0, cost_usd=0.0)
    return TurnRecord(
        run_id="r", dialogue_index=dialogue, db_id="db", turn=turn, input={},
        output=ConfigOutput(sql="SELECT 1", raw_response="", llm_calls=[call]),
        gold_sql="SELECT 1", execution=Execution(ok=True, rows=[[1]]), status="ok", qm=ex, ex=ex,
    )  # fmt: skip


def run(config: str, **kw) -> Run:
    base = Run(
        run_id=f"x_{config}", config=config, config_version="1", prompt_sha256="p", model="m", model_version="v",
        decoding={}, sample={"path": "s4_confirmation_s2026_n40.json", "sha256": "s"}, budget_usd=1.0,
        estimated_cost_usd=0.0, estimated_cost_upper_usd=0.0, spent_usd=0.0, started_at="t", updated_at="t",
        state="completed", prereg=dict(PREREG), data={"level": "n100", "tables_sha256": "h"},
    )  # fmt: skip
    return replace(base, **kw)


def runs(b_tokens: int = 300, lost_every: int = 0, n: int = 40) -> list[RunData]:
    a = [rec(i, t, 1000, 1) for i in range(n) for t in (1, 2, 3)]
    b = [
        rec(i, t, b_tokens, int(not (lost_every and i % lost_every == 0 and t == 2)))
        for i in range(n)
        for t in (1, 2, 3)
    ]
    return [RunData(run("A-min"), tuple(a)), RunData(run("A-min-estado"), tuple(b))]


def gate(recall: float = 97.0, provenance: float = 100.0) -> EfficiencyGate:
    return EfficiencyGate(recall=lambda _records: recall, provenance=lambda _records: provenance, resamples=500)


class TestCriteria:
    T = EfficiencyThresholds()

    def test_defaults_match_preregistration(self) -> None:
        assert (self.T.min_reduction, self.T.delta_pp, self.T.min_recall_pct, self.T.min_provenance_pct) == (
            0.30, 2.0, 95.0, 100.0,
        )  # fmt: skip

    def test_all_pass(self) -> None:
        c = self.T.decide(ratio_high=0.36, ex_low_pp=-1.8, recall_pct=96.9, provenance_pct=100.0)
        assert [x.name for x in c] == ["token_ratio_high", "ex_t2_low_pp", "g1b_pct", "provenance_pct"]
        assert all(x.passed for x in c)

    @pytest.mark.parametrize(
        ("kw", "failed"),
        [
            ({"ratio_high": 0.70}, "token_ratio_high"),  # borde: debe ser estrictamente menor
            ({"ex_low_pp": -2.0}, "ex_t2_low_pp"),  # borde: debe ser estrictamente mayor
            ({"recall_pct": 94.99}, "g1b_pct"),
            ({"provenance_pct": 99.9}, "provenance_pct"),
        ],
    )
    def test_each_criterion_and_edges(self, kw: dict, failed: str) -> None:
        values = {"ratio_high": 0.36, "ex_low_pp": -1.8, "recall_pct": 96.9, "provenance_pct": 100.0} | kw
        c = {x.name: x.passed for x in self.T.decide(**values)}
        assert [k for k, ok in c.items() if not ok] == [failed]

    def test_recall_edge_passes(self) -> None:
        c = self.T.decide(ratio_high=0.36, ex_low_pp=-1.8, recall_pct=95.0, provenance_pct=100.0)
        assert all(x.passed for x in c)


class TestGate:
    def test_pass_report_names_each_criterion(self) -> None:
        r = gate().evaluate(runs(), PREREG).to_dict()
        assert r["verdict"] == "pass"
        assert r["level"] == "n100" and r["prereg"] == PREREG
        assert {c["name"] for c in r["criteria"]} == {"token_ratio_high", "ex_t2_low_pp", "g1b_pct", "provenance_pct"}
        assert all({"value", "threshold", "passed"} <= set(c) for c in r["criteria"])
        assert r["token_ratio"]["ratio"] == pytest.approx(0.3)

    def test_fail_on_tokens_or_recall(self) -> None:
        assert gate().evaluate(runs(b_tokens=800), PREREG).verdict == "fail"
        assert gate(recall=90.0).evaluate(runs(), PREREG).verdict == "fail"
        assert gate(provenance=99.0).evaluate(runs(), PREREG).verdict == "fail"

    def test_fail_on_accuracy_loss(self) -> None:
        assert gate().evaluate(runs(lost_every=2), PREREG).verdict == "fail"  # pierde 20 de 80 aciertos en t = 2

    def test_deterministic(self) -> None:
        assert (
            gate().evaluate(runs(lost_every=7), PREREG).to_dict()
            == gate().evaluate(runs(lost_every=7), PREREG).to_dict()
        )

    @pytest.mark.parametrize(
        "change",
        [
            {"prereg": {}},  # ejecución sin registro previo
            {"prereg": {**PREREG, "sha256": "0" * 64}},  # registro previo modificado después de la ejecución
            {"data": {"level": "n50", "tables_sha256": "h"}},
            {"data": {"level": "n100", "tables_sha256": "otra"}},
            {"sample": {"path": "otra.json", "sha256": "t"}},
            {"model": "otro"},
            {"state": "stopped_error"},
            {"config": "C-min"},
        ],
    )
    def test_invalid_runs_rejected(self, change: dict) -> None:
        rs = runs()
        rs[1] = RunData(replace(rs[1].run, **change), rs[1].records)
        with pytest.raises(EfficiencyError):
            gate().evaluate(rs, PREREG)

    def test_prereg_required(self) -> None:
        with pytest.raises(EfficiencyError):
            gate().evaluate(runs(), {})


def test_cli_rejects_unversioned_prereg(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    prereg = tmp_path / "preregistro.md"
    prereg.write_text("# Registro previo\n", encoding="utf-8")
    assert cli.main(["efficiency-gate", "--runs", "a", "b", "--prereg", str(prereg)]) == 2
    assert "registro previo" in capsys.readouterr().err
