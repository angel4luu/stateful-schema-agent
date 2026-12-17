"""PairedBootstrap y PowerCalculator (T037; R7, FR-014, FR-017)."""

from __future__ import annotations

import math
import random

import pytest

from schema_agent.gate.stats import (
    DEFAULT_RESAMPLES,
    DEFAULT_SEED,
    Interval,
    PairedBootstrap,
    PowerCalculator,
    Ratio,
)


def constant(n: int, hits_a: int, hits_b: int, total: int) -> list[tuple[Ratio, Ratio]]:
    return [(Ratio(hits_a, total), Ratio(hits_b, total)) for _ in range(n)]


class TestPairedBootstrap:
    def test_defaults_follow_r7(self) -> None:
        assert (DEFAULT_RESAMPLES, DEFAULT_SEED) == (10_000, 2026)
        b = PairedBootstrap()
        assert (b.resamples, b.seed) == (10_000, 2026)

    def test_known_constant_difference(self) -> None:
        iv = PairedBootstrap(resamples=500).interval(constant(50, 5, 6, 10))
        assert iv.diff_pp == pytest.approx(10.0)
        assert (iv.low_pp, iv.high_pp) == (pytest.approx(10.0), pytest.approx(10.0))
        assert iv.se_pp == pytest.approx(0.0)
        assert iv.excludes_zero

    def test_aggregated_proportion_not_mean_of_ratios(self) -> None:
        # Diálogos de distinto tamaño: la diferencia es de proporciones agregadas (aciertos / turnos).
        pairs = [(Ratio(0, 1), Ratio(1, 1)), (Ratio(0, 9), Ratio(0, 9))]
        assert PairedBootstrap(resamples=10).interval(pairs).diff_pp == pytest.approx(10.0)

    def test_noisy_difference_interval_contains_truth_and_is_reproducible(self) -> None:
        rng = random.Random(7)
        pairs = []
        for _ in range(300):
            n = rng.randint(1, 4)
            a = sum(rng.random() < 0.55 for _ in range(n))
            b = sum(rng.random() < 0.65 for _ in range(n))
            pairs.append((Ratio(a, n), Ratio(b, n)))
        boot = PairedBootstrap(resamples=2000)
        iv = boot.interval(pairs)
        assert iv.low_pp < iv.diff_pp < iv.high_pp
        assert iv.low_pp < 10.0 < iv.high_pp
        assert iv.se_pp > 0
        assert boot.interval(pairs) == iv  # misma semilla → mismo intervalo
        assert PairedBootstrap(resamples=2000, seed=1).interval(pairs) != iv

    def test_same_resamples_for_both_configurations(self) -> None:
        # Pareado: si B = A en cada diálogo, todas las remuestras dan diferencia 0 aunque A varíe mucho.
        pairs = [(Ratio(h, 3), Ratio(h, 3)) for h in (0, 3, 1, 2, 3, 0)]
        iv = PairedBootstrap(resamples=300).interval(pairs)
        assert (iv.diff_pp, iv.low_pp, iv.high_pp, iv.se_pp) == (0.0, 0.0, 0.0, 0.0)

    def test_dialogues_without_turns_are_ignored_and_empty_input_rejected(self) -> None:
        pairs = [*constant(5, 1, 2, 2), (Ratio(0, 0), Ratio(0, 0))]
        assert PairedBootstrap(resamples=50).interval(pairs).diff_pp == pytest.approx(50.0)
        with pytest.raises(ValueError):
            PairedBootstrap().interval([])

    def test_to_dict(self) -> None:
        d = Interval(diff_pp=3.0, low_pp=0.5, high_pp=5.5, se_pp=1.2, n_dialogues=10).to_dict()
        assert d == {"diff_pp": 3.0, "low_pp": 0.5, "high_pp": 5.5, "se_pp": 1.2, "n_dialogues": 10, "level": 0.95}


class TestRatio:
    def test_invalid(self) -> None:
        with pytest.raises(ValueError):
            Ratio(3, 2)
        with pytest.raises(ValueError):
            Ratio(-1, 2)


class TestPowerCalculator:
    def test_smallest_n_meeting_the_detectable_difference(self) -> None:
        r = PowerCalculator().n_for(se_aj_pp=4.0, n_aj=60, capacity=1000)
        expected = math.ceil(60 * (2.80 * 4.0 / 3.0) ** 2)  # 836.3 → 837
        assert r.n == expected
        assert r.mdd_pp == pytest.approx(2.80 * 4.0 * math.sqrt(60 / expected))
        assert r.mdd_pp <= 3.0 and r.feasible

    def test_minimum_of_200(self) -> None:
        r = PowerCalculator().n_for(se_aj_pp=1.0, n_aj=60, capacity=1000)
        assert r.n == 200 and r.feasible

    def test_capped_by_capacity_and_reported_infeasible(self) -> None:
        r = PowerCalculator().n_for(se_aj_pp=6.0, n_aj=60, capacity=400)
        assert r.n == 400 and not r.feasible
        assert r.mdd_pp > 3.0
        assert r.required_n > 400

    @pytest.mark.parametrize(("n_aj", "capacity"), [(60, 0), (60, -1), (0, 1000)])
    def test_empty_capacity_or_tuning_rejected(self, n_aj: int, capacity: int) -> None:
        """Revisión de T043, hallazgo 6: sin capacidad o sin diálogos de ajuste, error claro (no ZeroDivision)."""
        with pytest.raises(ValueError, match=r"capacidad|ajuste"):
            PowerCalculator().n_for(se_aj_pp=4.0, n_aj=n_aj, capacity=capacity)

    def test_to_dict(self) -> None:
        d = PowerCalculator().n_for(se_aj_pp=4.0, n_aj=60, capacity=1000).to_dict()
        assert set(d) == {
            "n",
            "required_n",
            "se_aj_pp",
            "n_aj",
            "mdd_pp",
            "target_pp",
            "factor",
            "min_n",
            "capacity",
            "feasible",
        }
