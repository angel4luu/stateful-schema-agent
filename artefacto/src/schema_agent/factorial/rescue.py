"""Regla de rescate (FR-013) sobre el efecto del estado dentro del agente: (A-min-estado − A-min) en EX t ≥ 2.

Fijada por la autora el 2026-12-02 antes de ver resultados: se activa solo con un efecto de al menos +4,0 pp y el
límite inferior del intervalo al 95 % por encima de 0. No se modifica tras ver los resultados.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from schema_agent.gate.stats import Interval

MIN_EFFECT_PP = 4.0
MIN_LOW_PP = 0.0
_EPS = 1e-9


@dataclass(frozen=True, slots=True)
class RescueDecision:
    activate: bool
    effect_pp: float
    low_pp: float
    high_pp: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "activate": self.activate,
            "effect_pp": round(self.effect_pp, 4),
            "low_pp": round(self.low_pp, 4),
            "high_pp": round(self.high_pp, 4),
            "thresholds": {"min_effect_pp": MIN_EFFECT_PP, "low_pp_above": MIN_LOW_PP},
        }


class RescueRule:
    def decide(self, state_in_agent: Interval) -> RescueDecision:
        e = state_in_agent
        activate = e.diff_pp >= MIN_EFFECT_PP - _EPS and e.low_pp > MIN_LOW_PP
        return RescueDecision(activate=activate, effect_pp=e.diff_pp, low_pp=e.low_pp, high_pp=e.high_pp)
