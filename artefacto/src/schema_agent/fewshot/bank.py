"""Immutable in-memory example bank from SParC train (007, R1)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from schema_agent.data.sparc import load_dialogues
from schema_agent.fewshot.types import BankItem
from schema_agent.paths import MUESTRAS

# R1: the bank always excludes the tuning sample, also when the gate's questions are embedded.
TUNING_SAMPLE = MUESTRAS / "s2_tuning_s2026_n225.json"


class ExampleBank:
    def __init__(self, items: Sequence[BankItem], dialogue_count: int | None = None) -> None:
        self.items = tuple(sorted(items, key=lambda item: (item.dialogue_index, item.turn)))
        self.first = tuple(item for item in self.items if item.turn == 1)
        self.followup = tuple(item for item in self.items if item.turn >= 2)
        self.dialogue_count = (
            dialogue_count if dialogue_count is not None else len({i.dialogue_index for i in self.items})
        )
        self.database_count = len({item.db_id for item in self.items})
        pairs = [(item.dialogue_index, item.turn) for item in self.items]
        self.sha256 = hashlib.sha256(json.dumps(pairs, separators=(",", ":")).encode()).hexdigest()

    @classmethod
    def default(cls) -> ExampleBank:
        return cls.load([TUNING_SAMPLE])

    @classmethod
    def load(cls, exclude_samples: Sequence[Path], root: Path | None = None) -> ExampleBank:
        excluded: set[int] = set()
        for sample in exclude_samples:
            data = json.loads(Path(sample).read_text(encoding="utf-8"))
            excluded.update(int(d["index"]) for d in data["dialogues"])
        dialogues = [d for d in load_dialogues("train", root) if d.index not in excluded]
        items = [
            BankItem(
                dialogue_index=dialogue.index,
                turn=i + 1,
                db_id=dialogue.db_id,
                question=question,
                sql=dialogue.gold_sql[i],
                prev_question=dialogue.questions[i - 1] if i else None,
                prev_sql=dialogue.gold_sql[i - 1] if i else None,
            )
            for dialogue in dialogues
            for i, question in enumerate(dialogue.questions)
        ]
        return cls(items, dialogue_count=len(dialogues))
