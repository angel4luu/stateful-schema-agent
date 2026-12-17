"""Cosine retrieval over bank questions (007, R2)."""

from __future__ import annotations

import math
from typing import Literal

from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.types import BankItem, FewshotVariant, Retrieval, RetrievalItem
from schema_agent.models import TurnInput
from schema_agent.posthoc.embeddings import Embedder

TASK = "SEMANTIC_SIMILARITY"


class ExampleRetriever:
    def __init__(self, bank: ExampleBank, embedder: Embedder, variant: FewshotVariant) -> None:
        self.bank = bank
        self.embedder = embedder
        self.variant = variant
        self._vectors: dict[str, list[list[float]]] = {}

    def _text(self, item: BankItem) -> str:
        return self.variant.query_text(item.question, item.prev_question)

    def texts(self) -> list[str]:
        return list(dict.fromkeys(self._text(item) for item in self.bank.items))

    def _group(self, group: str) -> tuple[BankItem, ...]:
        return self.bank.first if group == "first" else self.bank.followup

    def retrieve(self, ti: TurnInput) -> Retrieval:
        group: Literal["first", "followup"] = "first" if ti.turn == 1 else "followup"
        candidates = self._group(group)
        if group not in self._vectors:
            self._vectors[group] = self.embedder.embed([self._text(item) for item in candidates], TASK)
        query = self.variant.query_text(ti.question, ti.previous_questions[-1] if ti.previous_questions else None)
        qvec = self.embedder.embed([query], TASK)[0]
        ranked = sorted(
            (
                (-math.sumprod(qvec, vector), item)
                for item, vector in zip(candidates, self._vectors[group], strict=True)
                if item.db_id != ti.db_id
            ),
            key=lambda pair: (pair[0], pair[1].dialogue_index, pair[1].turn),
        )[: self.variant.k]
        rows = tuple(
            RetrievalItem(
                item.dialogue_index,
                item.turn,
                item.db_id,
                -negative_score,
                item.question,
                item.sql,
                item.prev_question,
                item.prev_sql,
            )
            for negative_score, item in ranked
        )
        return Retrieval(self.variant, group, rows)
