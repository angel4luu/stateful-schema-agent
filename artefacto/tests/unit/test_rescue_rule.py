"""Regla de rescate (004, T021; FR-013): estado dentro del agente ≥ +4,0 pp en EX t ≥ 2 y límite inferior > 0."""

from __future__ import annotations

import pytest

from schema_agent.factorial.rescue import MIN_EFFECT_PP, MIN_LOW_PP, RescueRule
from schema_agent.gate.stats import Interval


def interval(diff: float, low: float) -> Interval:
    return Interval(diff_pp=diff, low_pp=low, high_pp=diff + 3, se_pp=1.5, n_dialogues=225)


@pytest.mark.parametrize(
    ("diff", "low", "activate"),
    [
        (3.99, 0.5, False),
        (4.00, 0.01, True),
        (6.00, 0.00, False),
        (6.00, -0.5, False),
        (8.00, 2.0, True),
    ],
)
def test_borders(diff: float, low: float, activate: bool) -> None:
    decision = RescueRule().decide(interval(diff, low))
    assert decision.activate is activate
    assert decision.effect_pp == diff and decision.low_pp == low


def test_thresholds_are_named_constants() -> None:
    assert (MIN_EFFECT_PP, MIN_LOW_PP) == (4.0, 0.0)
    d = RescueRule().decide(interval(5.0, 1.0)).to_dict()
    assert d["thresholds"] == {"min_effect_pp": 4.0, "low_pp_above": 0.0}
    assert d["activate"] is True
