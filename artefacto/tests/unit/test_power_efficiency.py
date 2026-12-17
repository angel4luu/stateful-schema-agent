"""T034a (005, FR-012; R7): potencia de la compuerta de eficiencia (r_sup < 0,70 y ΔEX_inf > −2 pp) para una lista de n,
con la variabilidad del ajuste en n100: monótona en n, determinista con la semilla 2026 y limitada por la capacidad."""

from __future__ import annotations

import pytest

from schema_agent.gate.stats import Interval
from schema_agent.models import ConfigOutput, Execution, LLMCall, TurnRecord
from schema_agent.scale.gate import EfficiencyThresholds
from schema_agent.scale.power import EfficiencyPower
from schema_agent.scale.ratio import TokenRatioBootstrap, TokenRatioEstimate


def estimate(diff: float = 1.26, se: float = 1.62, ratio: float = 0.347, ratio_se: float = 0.005) -> TokenRatioEstimate:
    ex = Interval(diff_pp=diff, low_pp=diff - 1.96 * se, high_pp=diff + 1.96 * se, se_pp=se, n_dialogues=225)
    return TokenRatioEstimate(
        ratio=ratio, ratio_low=ratio - 0.01, ratio_high=ratio + 0.01, ratio_se=ratio_se, ex=ex, n_dialogues=225
    )


def rec(dialogue: int, turn: int, tokens: int, ex: int) -> TurnRecord:
    call = LLMCall(model="m", model_version="v", input_tokens=tokens, output_tokens=5, latency_s=0.0, cost_usd=0.0)
    return TurnRecord(
        run_id="r", dialogue_index=dialogue, db_id="db", turn=turn, input={},
        output=ConfigOutput(sql="SELECT 1", raw_response="", llm_calls=[call]),
        gold_sql="SELECT 1", execution=Execution(ok=True, rows=[[1]]), status="ok", qm=ex, ex=ex,
    )  # fmt: skip


class TestPower:
    P = EfficiencyPower(EfficiencyThresholds())

    def test_monotone_in_n_and_bounded(self) -> None:
        rows = self.P.table(estimate(), [225, 400, 600, 829], capacity=829)
        powers = [r.power for r in rows]
        assert powers == sorted(powers) and all(0.0 <= p <= 1.0 for p in powers)
        assert all(r.power_ex_null <= r.power_ex for r in rows)  # con diferencia verdadera 0 la potencia es menor

    def test_known_value(self) -> None:
        # n = n_aj: P(ΔEX_inf > −2) = Φ((1,26 + 2)/1,62 − 1,96) ≈ Φ(0,052) ≈ 0,52; la razón pasa casi seguro
        row = self.P.table(estimate(), [225], capacity=829)[0]
        assert row.power_ratio == pytest.approx(1.0, abs=1e-6)
        assert row.power_ex == pytest.approx(0.521, abs=0.01)
        assert row.power == pytest.approx(row.power_ratio * row.power_ex)

    def test_capacity_limits_and_recommendation(self) -> None:
        rows = self.P.table(estimate(), [225, 400, 900], capacity=829)
        assert [r.n for r in rows] == [225, 400, 829]  # lo que supera la capacidad se sustituye por la capacidad
        assert self.P.recommend(rows, target=0.80).n == 829  # no llega al 80 %: toda la capacidad (R7)
        easy = self.P.table(estimate(diff=3.0, se=0.8), [225, 400, 829], capacity=829)
        assert self.P.recommend(easy, target=0.80).n == 225  # basta el menor n que llega al 80 %

    def test_invalid_capacity(self) -> None:
        with pytest.raises(ValueError):
            self.P.table(estimate(), [225], capacity=0)


def test_deterministic_from_records_with_seed() -> None:
    a = [rec(i, t, 1000, 1) for i in range(40) for t in (1, 2, 3)]
    b = [rec(i, t, 300 + 10 * (i % 5), int(i % 6 != 0 or t == 1)) for i in range(40) for t in (1, 2, 3)]
    p = EfficiencyPower(EfficiencyThresholds())
    t1 = p.table(TokenRatioBootstrap(resamples=400, seed=2026).estimate(a, b), [50, 100], capacity=100)
    t2 = p.table(TokenRatioBootstrap(resamples=400, seed=2026).estimate(a, b), [50, 100], capacity=100)
    assert [r.to_dict() for r in t1] == [r.to_dict() for r in t2]
