"""T022 (005, FR-008; R5): razón de tokens de entrada por turno y ΔEX t ≥ 2 en el mismo remuestreo por diálogo."""

from __future__ import annotations

import pytest

from schema_agent.models import ConfigOutput, Execution, LLMCall, TurnRecord
from schema_agent.scale.ratio import TokenRatioBootstrap, token_ratio


def rec(dialogue: int, turn: int, tokens: int, ex: int = 1, calls: int = 1) -> TurnRecord:
    call = LLMCall(model="m", model_version="v", input_tokens=tokens, output_tokens=5, latency_s=0.0, cost_usd=0.0)
    return TurnRecord(
        run_id="r", dialogue_index=dialogue, db_id="db", turn=turn, input={},
        output=ConfigOutput(sql="SELECT 1", raw_response="", llm_calls=[call] * calls),
        gold_sql="SELECT 1", execution=Execution(ok=True, rows=[[1]]), status="ok", qm=ex, ex=ex,
    )  # fmt: skip


def runs(a_tokens=1000, b_tokens=300, n=30):
    a = [rec(i, t, a_tokens, ex=1) for i in range(n) for t in (1, 2, 3)]
    b = [rec(i, t, b_tokens, ex=int(not (i % 10 == 0 and t == 2))) for i in range(n) for t in (1, 2, 3)]
    return a, b


class TestTokenRatio:
    def test_sum_over_all_calls_and_turns(self):
        a = [rec(0, 1, 100), rec(0, 2, 100, calls=2)]  # 300 tokens en A
        b = [rec(0, 1, 60), rec(0, 2, 30)]  # 90 en B
        assert token_ratio(a, b) == pytest.approx(0.3)

    def test_unpaired_records_are_error(self):
        a, b = runs()
        with pytest.raises(ValueError):
            token_ratio(a, b[:-1])
        with pytest.raises(ValueError):
            TokenRatioBootstrap(resamples=100).estimate(a[:-3], b)


class TestBootstrap:
    def test_point_and_interval(self):
        a, b = runs()
        est = TokenRatioBootstrap(resamples=2000, seed=2026).estimate(a, b)
        assert est.ratio == pytest.approx(0.3)
        assert est.ratio_low == pytest.approx(0.3) and est.ratio_high == pytest.approx(0.3)  # razón constante
        assert est.ex.diff_pp == pytest.approx(-100 * 3 / 60)  # 3 aciertos perdidos de 60 turnos t ≥ 2
        assert est.ex.low_pp <= est.ex.diff_pp <= est.ex.high_pp
        assert est.n_dialogues == 30

    def test_same_resamples_as_paired_bootstrap(self):
        """ΔEX coincide con `PairedBootstrap` de 003 (mismas remuestras con la misma semilla)."""
        from schema_agent.gate.measures import Metric, by_dialogue, paired
        from schema_agent.gate.stats import PairedBootstrap

        a, b = runs()
        est = TokenRatioBootstrap(resamples=500, seed=2026).estimate(a, b)
        ref = PairedBootstrap(resamples=500, seed=2026).interval(paired(by_dialogue(a), by_dialogue(b), Metric.EX))
        assert (est.ex.low_pp, est.ex.high_pp) == (ref.low_pp, ref.high_pp)

    def test_varying_ratio_interval_and_determinism(self):
        a = [rec(i, t, 1000) for i in range(40) for t in (1, 2)]
        b = [rec(i, t, 200 + 20 * i) for i in range(40) for t in (1, 2)]
        e1 = TokenRatioBootstrap(resamples=1000, seed=2026).estimate(a, b)
        e2 = TokenRatioBootstrap(resamples=1000, seed=2026).estimate(a, b)
        assert e1 == e2
        assert e1.ratio_low < e1.ratio < e1.ratio_high
        assert set(e1.to_dict()) >= {"ratio", "ratio_low", "ratio_high", "ex", "n_dialogues", "reduction_pct"}
