"""Potencia de la compuerta de eficiencia de 005 (FR-012; research.md, R7), sin llamar al modelo.

Con la variabilidad del ajuste en n100 (errores típicos por *bootstrap* pareado por diálogo, semilla fija), el error
típico con n diálogos se escala como SE_aj · √(n_aj / n) y, suponiendo que la razón y ΔEX verdaderas son las del ajuste:

  P(r_sup < 1 − reducción) = Φ((1 − reducción − r) / SE_r(n) − z)
  P(ΔEX_inf > −δ)          = Φ((ΔEX + δ) / SE_d(n) − z)

La potencia conjunta es el producto (aproximación de independencia; la parte de la razón es ≈ 1 con estos datos). Se
informa también la potencia de ΔEX si la diferencia verdadera fuera 0 (escenario prudente de R7).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist
from typing import Any

from schema_agent.scale.gate import EfficiencyThresholds
from schema_agent.scale.ratio import TokenRatioEstimate

_N = NormalDist()
Z = _N.inv_cdf(0.975)


@dataclass(frozen=True, slots=True)
class PowerRow:
    n: int
    power: float
    power_ratio: float
    power_ex: float
    power_ex_null: float
    se_ratio: float
    se_ex_pp: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "power": round(self.power, 6),
            "power_ratio": round(self.power_ratio, 6),
            "power_ex": round(self.power_ex, 6),
            "power_ex_null": round(self.power_ex_null, 6),
            "se_ratio": round(self.se_ratio, 6),
            "se_ex_pp": round(self.se_ex_pp, 6),
        }


class EfficiencyPower:
    def __init__(self, thresholds: EfficiencyThresholds) -> None:
        self.thresholds = thresholds

    def row(self, est: TokenRatioEstimate, n: int) -> PowerRow:
        scale = math.sqrt(est.n_dialogues / n)
        se_r, se_d = est.ratio_se * scale, est.ex.se_pp * scale
        p_r = (
            _N.cdf((self.thresholds.max_ratio_high - est.ratio) / se_r - Z)
            if se_r
            else float(est.ratio < self.thresholds.max_ratio_high)
        )
        delta = self.thresholds.delta_pp
        p_d = _N.cdf((est.ex.diff_pp + delta) / se_d - Z) if se_d else float(est.ex.diff_pp > -delta)
        p_d0 = _N.cdf(delta / se_d - Z) if se_d else 1.0
        return PowerRow(
            n=n, power=p_r * p_d, power_ratio=p_r, power_ex=p_d, power_ex_null=p_d0, se_ratio=se_r, se_ex_pp=se_d
        )

    def table(self, est: TokenRatioEstimate, ns: Sequence[int], capacity: int) -> list[PowerRow]:
        """Una fila por n de la lista; un n mayor que la capacidad restante se sustituye por la capacidad."""
        if capacity < 1:
            raise ValueError(f"capacidad = {capacity}: no quedan diálogos para la confirmación")
        sizes = sorted({min(n, capacity) for n in ns if n >= 1})
        return [self.row(est, n) for n in sizes]

    @staticmethod
    def recommend(rows: Sequence[PowerRow], target: float = 0.80) -> PowerRow:
        """R7: el menor n que alcanza la potencia objetivo; si ninguno, el mayor (toda la capacidad)."""
        reaching = [r for r in rows if r.power >= target]
        return min(reaching, key=lambda r: r.n) if reaching else max(rows, key=lambda r: r.n)
