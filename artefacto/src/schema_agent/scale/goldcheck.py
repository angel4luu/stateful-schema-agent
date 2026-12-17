"""Comprobación del SQL de referencia en la base original y en la ampliada (005, FR-003; research.md, R4).

El resultado se compara como en la EX oficial: multiconjunto de filas o, si la consulta tiene `ORDER BY`, lista. El
informe guarda recuentos e identificadores de turno, nunca filas.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from schema_agent.data.sparc import db_path
from schema_agent.harness.sql_exec import TIMEOUT_S, execute
from schema_agent.models import Dialogue


def same_result(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]], ordered: bool) -> bool:
    if ordered:
        return [tuple(r) for r in a] == [tuple(r) for r in b]
    return Counter(tuple(r) for r in a) == Counter(tuple(r) for r in b)


@dataclass(frozen=True, slots=True)
class GoldCheckReport:
    level: str
    dialogues: int
    turns_checked: int
    mismatches: int
    errors_original: int
    errors_enlarged: int
    mismatch_refs: list[list[int]] = field(default_factory=list)  # [índice del diálogo, turno]

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "dialogues": self.dialogues,
            "turns_checked": self.turns_checked,
            "mismatches": self.mismatches,
            "errors_original": self.errors_original,
            "errors_enlarged": self.errors_enlarged,
            "mismatch_refs": self.mismatch_refs,
        }


class GoldCheck:
    def __init__(self, original_root: Path | str | None, enlarged_root: Path | str, timeout_s: float = TIMEOUT_S):
        self.original_root = original_root
        self.enlarged_root = enlarged_root
        self.timeout_s = timeout_s

    def run(self, level: str, dialogues: Sequence[Dialogue]) -> GoldCheckReport:
        turns = mismatches = err_a = err_b = 0
        refs: list[list[int]] = []
        for d in dialogues:
            a_db, b_db = db_path(d.db_id, self.original_root), db_path(d.db_id, self.enlarged_root)
            for t, sql in enumerate(d.gold_sql, start=1):
                a = execute(a_db, sql, timeout_s=self.timeout_s)
                b = execute(b_db, sql, timeout_s=self.timeout_s)
                turns += 1
                err_a += not a.ok
                err_b += not b.ok
                same = a.ok == b.ok and (not a.ok or same_result(a.rows, b.rows, "order by" in sql.lower()))
                if not same:
                    mismatches += 1
                    refs.append([d.index, t])
        return GoldCheckReport(level, len(dialogues), turns, mismatches, err_a, err_b, refs)
