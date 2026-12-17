"""`ContrastBootstrap`: contraste lineal de las proporciones agregadas de varios brazos pareados por diálogo (R8).

Con pesos (−1, 1) coincide con `PairedBootstrap` de 003 (mismas remuestras); con (1, −1, −1, 1) sobre (A0, C-min,
A-min, A-min-estado) da la interacción del diseño 2 × 2: (A-min-estado − A-min) − (C-min − A0). Todos los brazos se
remuestrean con los mismos diálogos, porque los contrastes comparten diálogos y no son independientes.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from statistics import pstdev

from schema_agent.gate.stats import DEFAULT_RESAMPLES, DEFAULT_SEED, LEVEL, Interval, Ratio, _percentile

INTERACTION = (1.0, -1.0, -1.0, 1.0)


def _value_pp(weights: Sequence[float], hits: Sequence[int], totals: Sequence[int]) -> float:
    return 100.0 * sum(w * (h / t if t else 0.0) for w, h, t in zip(weights, hits, totals, strict=True))


class ContrastBootstrap:
    def __init__(self, resamples: int = DEFAULT_RESAMPLES, seed: int = DEFAULT_SEED) -> None:
        self.resamples = resamples
        self.seed = seed

    def interval(self, arms: Sequence[Sequence[Ratio]], weights: Sequence[float]) -> Interval:
        """`arms[k][i]` = proporción del brazo k en el diálogo i. Se ignoran los diálogos sin casos en ningún brazo."""
        if len(weights) != len(arms):
            raise ValueError(f"hay {len(arms)} brazos y {len(weights)} pesos")
        if len({len(arm) for arm in arms}) != 1:
            raise ValueError("los brazos no tienen los mismos diálogos")
        kept = [i for i in range(len(arms[0])) if any(arm[i].total for arm in arms)]
        if not kept:
            raise ValueError("no hay diálogos con casos")
        hits = [[arm[i].hits for i in kept] for arm in arms]
        totals = [[arm[i].total for i in kept] for arm in arms]
        point = _value_pp(weights, [sum(h) for h in hits], [sum(t) for t in totals])
        rng = random.Random(self.seed)
        n = len(kept)
        population = range(n)
        values = []
        for _ in range(self.resamples):
            idx = rng.choices(population, k=n)
            values.append(
                _value_pp(
                    weights,
                    [sum(h[i] for i in idx) for h in hits],
                    [sum(t[i] for i in idx) for t in totals],
                )
            )
        values.sort()
        alpha = (1 - LEVEL) / 2
        return Interval(
            diff_pp=point,
            low_pp=_percentile(values, alpha),
            high_pp=_percentile(values, 1 - alpha),
            se_pp=pstdev(values),
            n_dialogues=n,
        )
