"""Estadísticas de corrección y EX tras turno anterior correcto o erróneo (FR-012), desde los registros."""

from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from schema_agent.gate.measures import by_dialogue
from schema_agent.gate.stats import Ratio
from schema_agent.models import TurnRecord


@dataclass(frozen=True, slots=True)
class CorrectionStats:
    turns: int
    corrected_turns: int  # turnos con disparo (y, salvo desbordamiento, una llamada de corrección)
    changed: int  # el SQL final difiere del primero
    wrong_to_right: int  # cambiados con el primer SQL incorrecto y el final correcto (EX oficial)
    right_to_wrong: int  # cambiados con el primer SQL correcto y el final incorrecto
    by_trigger: dict[str, int]
    by_reason: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        def pct(n: int) -> float:
            return round(100.0 * n / self.turns, 4) if self.turns else 0.0

        return {
            "turns": self.turns,
            "corrected_turns": self.corrected_turns,
            "rate_pct": pct(self.corrected_turns),
            "changed": self.changed,
            "changed_pct": pct(self.changed),
            "wrong_to_right": self.wrong_to_right,
            "right_to_wrong": self.right_to_wrong,
            "by_trigger": dict(sorted(self.by_trigger.items())),
            "by_reason": dict(sorted(self.by_reason.items())),
        }


def correction_stats(records: Sequence[TurnRecord], first_ex: Callable[[TurnRecord], bool]) -> CorrectionStats:
    """`first_ex(r)`: EX del primer SQL del turno con la evaluación oficial (solo se llama en los turnos cambiados)."""
    triggers: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    changed = wrong_to_right = right_to_wrong = 0
    for r in records:
        step = r.output.details.get("agentic")
        if step is None:
            continue
        reasons[step["reason"]] += 1
        if step["correction"] is not None:
            triggers[step["correction"]["trigger"]] += 1
        if step["final_sql"] != step["first"]["sql"]:
            changed += 1
            before = first_ex(r)
            wrong_to_right += int(not before and bool(r.ex))
            right_to_wrong += int(before and not r.ex)
    return CorrectionStats(
        turns=len(records),
        corrected_turns=sum(triggers.values()),
        changed=changed,
        wrong_to_right=wrong_to_right,
        right_to_wrong=right_to_wrong,
        by_trigger=dict(triggers),
        by_reason=dict(reasons),
    )


def ex_after_previous(records: Iterable[TurnRecord]) -> dict[str, Ratio]:
    """EX de los turnos t ≥ 2 según el EX del turno anterior del mismo diálogo (arrastre de errores)."""
    counts = {"previous_correct": [0, 0], "previous_wrong": [0, 0]}
    for recs in by_dialogue(records).values():
        for prev, cur in itertools.pairwise(recs):
            key = "previous_correct" if prev.ex else "previous_wrong"
            counts[key][0] += cur.ex
            counts[key][1] += 1
    return {k: Ratio(h, t) for k, (h, t) in counts.items()}
