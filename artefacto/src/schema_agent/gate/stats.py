"""Estadística de la compuerta, sin lógica del protocolo (R7, FR-014, FR-017).

- `PairedBootstrap`: diferencia de proporciones agregadas entre dos configuraciones con *bootstrap* pareado por
  diálogo: las mismas remuestras de diálogos (con reemplazo) para las dos; intervalo de percentiles al 95 %.
- `PowerCalculator`: menor n de diálogos con 2,80 · SE(n) ≤ 3 pp, suponiendo SE(n) = SE_aj · √(n_aj / n), con n ≥ 200
  y n ≤ capacidad (potencia del 80 %, α = 0,05 bilateral).
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import pstdev
from typing import Any

DEFAULT_RESAMPLES = 10_000
DEFAULT_SEED = 2026
LEVEL = 0.95


@dataclass(frozen=True, slots=True)
class Ratio:
    """Aciertos sobre casos de un diálogo (p. ej., EX en sus turnos t ≥ 2, o IM con total 1)."""

    hits: int
    total: int

    def __post_init__(self) -> None:
        if self.total < 0 or not 0 <= self.hits <= self.total:
            raise ValueError(f"proporción inválida: {self.hits}/{self.total}")


@dataclass(frozen=True, slots=True)
class Interval:
    """Diferencia B − A en puntos porcentuales, intervalo de percentiles y error típico del *bootstrap*."""

    diff_pp: float
    low_pp: float
    high_pp: float
    se_pp: float
    n_dialogues: int

    @property
    def excludes_zero(self) -> bool:
        return self.low_pp > 0 or self.high_pp < 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "diff_pp": round(self.diff_pp, 4),
            "low_pp": round(self.low_pp, 4),
            "high_pp": round(self.high_pp, 4),
            "se_pp": round(self.se_pp, 4),
            "n_dialogues": self.n_dialogues,
            "level": LEVEL,
        }


def _diff_pp(a_hits: int, a_total: int, b_hits: int, b_total: int) -> float:
    return 100.0 * (b_hits / b_total - a_hits / a_total) if a_total and b_total else 0.0


def _percentile(sorted_values: Sequence[float], q: float) -> float:
    """Percentil con interpolación lineal (como `numpy.percentile` por defecto)."""
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


class PairedBootstrap:
    def __init__(self, resamples: int = DEFAULT_RESAMPLES, seed: int = DEFAULT_SEED) -> None:
        self.resamples = resamples
        self.seed = seed

    def interval(self, pairs: Sequence[tuple[Ratio, Ratio]]) -> Interval:
        """`pairs[i]` = (A, B) del diálogo i. Se ignoran los diálogos sin casos en ninguna de las dos."""
        kept = [(a, b) for a, b in pairs if a.total or b.total]
        if not kept:
            raise ValueError("no hay diálogos con casos")
        ah = [a.hits for a, _ in kept]
        at = [a.total for a, _ in kept]
        bh = [b.hits for _, b in kept]
        bt = [b.total for _, b in kept]
        point = _diff_pp(sum(ah), sum(at), sum(bh), sum(bt))
        rng = random.Random(self.seed)
        n = len(kept)
        population = range(n)
        diffs = []
        for _ in range(self.resamples):
            idx = rng.choices(population, k=n)
            diffs.append(
                _diff_pp(
                    sum(ah[i] for i in idx), sum(at[i] for i in idx), sum(bh[i] for i in idx), sum(bt[i] for i in idx)
                )
            )
        diffs.sort()
        alpha = (1 - LEVEL) / 2
        return Interval(
            diff_pp=point,
            low_pp=_percentile(diffs, alpha),
            high_pp=_percentile(diffs, 1 - alpha),
            se_pp=pstdev(diffs),
            n_dialogues=n,
        )


@dataclass(frozen=True, slots=True)
class PowerResult:
    n: int
    required_n: int  # n sin el tope de la capacidad
    se_aj_pp: float
    n_aj: int
    mdd_pp: float  # diferencia mínima detectable con n: 2,80 · SE_aj · √(n_aj / n)
    target_pp: float
    factor: float
    min_n: int
    capacity: int

    @property
    def feasible(self) -> bool:
        return self.mdd_pp <= self.target_pp + 1e-9

    def to_dict(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "required_n": self.required_n,
            "se_aj_pp": round(self.se_aj_pp, 4),
            "n_aj": self.n_aj,
            "mdd_pp": round(self.mdd_pp, 4),
            "target_pp": self.target_pp,
            "factor": self.factor,
            "min_n": self.min_n,
            "capacity": self.capacity,
            "feasible": self.feasible,
        }


class PowerCalculator:
    def __init__(self, target_pp: float = 3.0, factor: float = 2.80, min_n: int = 200) -> None:
        self.target_pp = target_pp
        self.factor = factor
        self.min_n = min_n

    def mdd(self, se_aj_pp: float, n_aj: int, n: int) -> float:
        return self.factor * se_aj_pp * math.sqrt(n_aj / n)

    def n_for(self, se_aj_pp: float, n_aj: int, capacity: int) -> PowerResult:
        if capacity < 1:
            raise ValueError(f"capacidad = {capacity}: el grupo de confirmación no tiene diálogos")
        if n_aj < 1:
            raise ValueError(f"n_aj = {n_aj}: el ajuste no tiene diálogos")
        exact = n_aj * (self.factor * se_aj_pp / self.target_pp) ** 2
        required = max(self.min_n, math.ceil(exact - 1e-9))
        n = min(required, capacity)
        return PowerResult(
            n=n,
            required_n=required,
            se_aj_pp=se_aj_pp,
            n_aj=n_aj,
            mdd_pp=self.mdd(se_aj_pp, n_aj, n),
            target_pp=self.target_pp,
            factor=self.factor,
            min_n=self.min_n,
            capacity=capacity,
        )
