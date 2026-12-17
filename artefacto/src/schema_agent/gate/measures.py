"""Medidas por diálogo a partir de los registros de turno (R7): la unidad del *bootstrap* es el diálogo.

- EX y QM en los turnos t ≥ 2 (`Ratio` = aciertos / turnos t ≥ 2 del diálogo).
- IM: 1 si todos los turnos del diálogo tienen QM = 1 (como en S1).
- EX por grupo de turno (2, 3, ≥ 4) y coste medio por turno (todos los turnos).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from enum import StrEnum

from schema_agent.gate.stats import Ratio
from schema_agent.models import TurnRecord

TURN_GROUPS = ("2", "3", "≥4")


class Metric(StrEnum):
    QM = "qm"
    IM = "im"
    EX = "ex"


def by_dialogue(records: Iterable[TurnRecord]) -> dict[int, list[TurnRecord]]:
    out: dict[int, list[TurnRecord]] = defaultdict(list)
    for r in records:
        out[r.dialogue_index].append(r)
    for recs in out.values():
        recs.sort(key=lambda r: r.turn)
    return dict(out)


def turn_group(turn: int) -> str:
    return "≥4" if turn >= 4 else str(turn)


def _later(recs: Sequence[TurnRecord], keep: Callable[[TurnRecord], bool] = lambda r: True) -> list[TurnRecord]:
    return [r for r in recs if r.turn >= 2 and keep(r)]


def dialogue_ratio(recs: Sequence[TurnRecord], metric: Metric, group: str | None = None) -> Ratio:
    if metric is Metric.IM:
        return Ratio(int(all(r.qm for r in recs)), 1)
    later = _later(recs, (lambda r: turn_group(r.turn) == group) if group else (lambda r: True))
    hits = sum(r.ex if metric is Metric.EX else r.qm for r in later)
    return Ratio(hits, len(later))


def paired(
    a: Mapping[int, Sequence[TurnRecord]],
    b: Mapping[int, Sequence[TurnRecord]],
    metric: Metric,
    group: str | None = None,
) -> list[tuple[Ratio, Ratio]]:
    """Pares (A, B) por diálogo, en el orden de los índices; exige los mismos diálogos en las dos."""
    if a.keys() != b.keys():
        raise ValueError("las ejecuciones no tienen los mismos diálogos")
    return [(dialogue_ratio(a[i], metric, group), dialogue_ratio(b[i], metric, group)) for i in sorted(a)]


def pct(ratios: Iterable[Ratio]) -> float:
    rs = list(ratios)
    total = sum(r.total for r in rs)
    return 100.0 * sum(r.hits for r in rs) / total if total else 0.0


def cost_per_turn(records: Sequence[TurnRecord]) -> float:
    return sum(r.output.totals(with_retries=False)["usd"] for r in records) / len(records) if records else 0.0
