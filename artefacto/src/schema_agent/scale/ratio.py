"""Razón de *tokens* de entrada por turno y diferencia de EX en t ≥ 2, en el mismo *bootstrap* pareado por diálogo
(005, FR-008; research.md, R5).

r = Σ tokens(B) / Σ tokens(A) sobre los mismos turnos (todas las llamadas del turno: generación y corrección), con B =
A-min-estado y A = A-min. Las remuestras de diálogos son las de `PairedBootstrap` de 003 (misma semilla y mismo orden de
diálogos), de modo que ΔEX coincide con la de 003 y la razón se calcula sobre las mismas remuestras.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import pstdev
from typing import Any

from schema_agent.gate.measures import Metric, by_dialogue, paired
from schema_agent.gate.stats import DEFAULT_RESAMPLES, DEFAULT_SEED, LEVEL, Interval, _diff_pp, _percentile
from schema_agent.models import TurnRecord


def turn_input_tokens(record: TurnRecord) -> int:
    return int(record.output.totals(with_retries=False)["input_tokens"])


def _check_paired(a: Sequence[TurnRecord], b: Sequence[TurnRecord]) -> None:
    keys_a = sorted((r.dialogue_index, r.turn) for r in a)
    keys_b = sorted((r.dialogue_index, r.turn) for r in b)
    if keys_a != keys_b:
        raise ValueError("las ejecuciones no tienen los mismos turnos (¿otra muestra?)")


def token_ratio(a: Sequence[TurnRecord], b: Sequence[TurnRecord]) -> float:
    _check_paired(a, b)
    total_a = sum(turn_input_tokens(r) for r in a)
    if not total_a:
        raise ValueError("la ejecución de referencia no tiene tokens de entrada")
    return sum(turn_input_tokens(r) for r in b) / total_a


@dataclass(frozen=True, slots=True)
class TokenRatioEstimate:
    ratio: float
    ratio_low: float
    ratio_high: float
    ratio_se: float
    ex: Interval  # ΔEX t ≥ 2 (B − A), en pp
    n_dialogues: int

    @property
    def reduction_pct(self) -> float:
        return 100.0 * (1.0 - self.ratio)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ratio": round(self.ratio, 6),
            "ratio_low": round(self.ratio_low, 6),
            "ratio_high": round(self.ratio_high, 6),
            "ratio_se": round(self.ratio_se, 6),
            "reduction_pct": round(self.reduction_pct, 4),
            "ex": self.ex.to_dict(),
            "n_dialogues": self.n_dialogues,
            "level": LEVEL,
        }


class TokenRatioBootstrap:
    def __init__(self, resamples: int = DEFAULT_RESAMPLES, seed: int = DEFAULT_SEED) -> None:
        self.resamples = resamples
        self.seed = seed

    def estimate(self, a: Sequence[TurnRecord], b: Sequence[TurnRecord]) -> TokenRatioEstimate:
        _check_paired(a, b)
        ga, gb = by_dialogue(a), by_dialogue(b)
        pairs = paired(ga, gb, Metric.EX)
        order = sorted(ga)
        # Mismos diálogos que `PairedBootstrap`: los que tienen turnos t ≥ 2.
        kept = [i for i, (ra, rb) in zip(order, pairs, strict=True) if ra.total or rb.total]
        if not kept:
            raise ValueError("no hay diálogos con turnos t ≥ 2")
        pos = {i: k for k, i in enumerate(order)}
        ah = [pairs[pos[i]][0].hits for i in kept]
        at = [pairs[pos[i]][0].total for i in kept]
        bh = [pairs[pos[i]][1].hits for i in kept]
        bt = [pairs[pos[i]][1].total for i in kept]
        ta = [sum(turn_input_tokens(r) for r in ga[i]) for i in kept]
        tb = [sum(turn_input_tokens(r) for r in gb[i]) for i in kept]
        n = len(kept)
        rng = random.Random(self.seed)
        population = range(n)
        diffs, ratios = [], []
        for _ in range(self.resamples):
            idx = rng.choices(population, k=n)
            diffs.append(
                _diff_pp(
                    sum(ah[i] for i in idx), sum(at[i] for i in idx), sum(bh[i] for i in idx), sum(bt[i] for i in idx)
                )
            )
            den = sum(ta[i] for i in idx)
            ratios.append(sum(tb[i] for i in idx) / den if den else 0.0)
        diffs.sort()
        ratios.sort()
        alpha = (1 - LEVEL) / 2
        ex = Interval(
            diff_pp=_diff_pp(sum(ah), sum(at), sum(bh), sum(bt)),
            low_pp=_percentile(diffs, alpha),
            high_pp=_percentile(diffs, 1 - alpha),
            se_pp=pstdev(diffs),
            n_dialogues=n,
        )
        return TokenRatioEstimate(
            ratio=sum(tb) / sum(ta),
            ratio_low=_percentile(ratios, alpha),
            ratio_high=_percentile(ratios, 1 - alpha),
            ratio_se=pstdev(ratios),
            ex=ex,
            n_dialogues=n,
        )
