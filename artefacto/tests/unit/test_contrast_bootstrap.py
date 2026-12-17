"""`ContrastBootstrap` (004, T019; R8): contraste lineal de proporciones de varios brazos pareados por diálogo."""

from __future__ import annotations

import random

import pytest

from schema_agent.factorial.contrast import INTERACTION, ContrastBootstrap
from schema_agent.gate.stats import PairedBootstrap, Ratio


def arms_small() -> list[list[Ratio]]:
    # Cuatro brazos (A0, C-min, A-min, A-min-estado) sobre tres diálogos.
    return [
        [Ratio(1, 2), Ratio(0, 1), Ratio(2, 3)],
        [Ratio(1, 2), Ratio(1, 1), Ratio(2, 3)],
        [Ratio(2, 2), Ratio(0, 1), Ratio(2, 3)],
        [Ratio(2, 2), Ratio(1, 1), Ratio(3, 3)],
    ]


def test_point_estimate_is_difference_of_differences() -> None:
    arms = arms_small()
    p = [100.0 * sum(r.hits for r in arm) / sum(r.total for r in arm) for arm in arms]
    expected = (p[3] - p[2]) - (p[1] - p[0])
    got = ContrastBootstrap(resamples=200).interval(arms, INTERACTION)
    assert got.diff_pp == pytest.approx(expected)
    assert got.n_dialogues == 3
    assert got.low_pp <= got.diff_pp <= got.high_pp


def test_reproducible_with_seed() -> None:
    a = ContrastBootstrap(resamples=500, seed=7).interval(arms_small(), INTERACTION)
    b = ContrastBootstrap(resamples=500, seed=7).interval(arms_small(), INTERACTION)
    assert a == b


def test_two_arm_contrast_matches_paired_bootstrap() -> None:
    rng = random.Random(1)
    a, b = [], []
    for _ in range(40):
        total = rng.randint(1, 5)
        a.append(Ratio(rng.randint(0, total), total))
        b.append(Ratio(rng.randint(0, total), total))
    paired = PairedBootstrap(resamples=1000, seed=2026).interval(list(zip(a, b, strict=True)))
    contrast = ContrastBootstrap(resamples=1000, seed=2026).interval([a, b], (-1.0, 1.0))
    assert contrast == paired


def test_arms_must_share_dialogues() -> None:
    arms = arms_small()
    arms[2] = arms[2][:2]
    with pytest.raises(ValueError, match="diálogos"):
        ContrastBootstrap(resamples=10).interval(arms, INTERACTION)


def test_weights_must_match_arms() -> None:
    with pytest.raises(ValueError, match="pesos"):
        ContrastBootstrap(resamples=10).interval(arms_small(), (1.0, -1.0))


def test_interaction_weights() -> None:
    assert INTERACTION == (1.0, -1.0, -1.0, 1.0)
