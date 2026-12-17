"""Single-call example wrapper for frozen A0 and C-min (007, R5)."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from schema_agent.agentic.config import SingleCallConfig
from schema_agent.configs.p import extract_sql
from schema_agent.configs.stateful import StatefulConfig
from schema_agent.fewshot.block import insert_block, render_block
from schema_agent.fewshot.retrieval import ExampleRetriever
from schema_agent.fewshot.types import Retrieval
from schema_agent.fewshot.values import ValueFixer
from schema_agent.llm.client import LLMClient
from schema_agent.models import ConfigOutput, TurnInput

PROMPT_PATH = Path(__file__).parent / "prompts" / "ejemplos.txt"


def module_hash(bank_sha256: str) -> str:
    template_hash = hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()
    return template_hash + bank_sha256


CacheKey = tuple[str, int, tuple[str, ...], str]
RetrievalCache = dict[CacheKey, tuple[Retrieval, float]]


class FewshotWrapper:
    def __init__(
        self,
        inner: SingleCallConfig,
        client: LLMClient,
        retriever: ExampleRetriever,
        fixer_for: Callable[[str], ValueFixer] | None,
        cache: RetrievalCache | None = None,
    ) -> None:
        self.inner = inner
        self.client = client
        self.retriever = retriever
        self.fixer_for = fixer_for
        self.cache: RetrievalCache = cache if cache is not None else {}
        self.header = PROMPT_PATH.read_text(encoding="utf-8").strip()
        self.prompt_sha256 = hashlib.sha256(
            (inner.prompt_sha256 + module_hash(retriever.bank.sha256)).encode()
        ).hexdigest()
        self.params_sha256 = inner.params_sha256

    @staticmethod
    def _key(ti: TurnInput) -> CacheKey:
        return ti.db_id, ti.turn, tuple(ti.previous_questions), ti.question

    def start_dialogue(self, db_id: str) -> None:
        self.inner.start_dialogue(db_id)
        self.cache.clear()

    def _base(self, ti: TurnInput) -> tuple[str, dict[str, Any]]:
        if isinstance(self.inner, StatefulConfig):
            return self.inner._prepare(ti)
        return self.inner.build_prompt(ti), {}

    def _retrieve(self, ti: TurnInput) -> tuple[Retrieval, float]:
        key = self._key(ti)
        cached = self.cache.get(key)
        if cached is None:
            start = time.monotonic()
            cached = self.retriever.retrieve(ti), (time.monotonic() - start) * 1000
            self.cache[key] = cached
        return cached

    def build_prompt(self, ti: TurnInput) -> str:
        base, _ = self._base(ti)
        retrieval, _ = self._retrieve(ti)
        return insert_block(base, render_block(retrieval, self.header))

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        ti = turn_input
        base, details = self._base(ti)
        retrieval, retrieval_ms = self._retrieve(ti)
        prompt = insert_block(base, render_block(retrieval, self.header))
        raw, call = self.client.generate(prompt)
        sql = extract_sql(raw)
        fixes: list[dict[str, Any]] = []
        start = time.monotonic()
        if self.fixer_for is not None:
            sql, results = self.fixer_for(ti.db_id).fix(sql)
            fixes = [fix.to_dict() for fix in results]
        latency_ms = retrieval_ms + (time.monotonic() - start) * 1000
        fewshot = {
            "variant": self.retriever.variant.value,
            "k": self.retriever.variant.k,
            "bank_sha256": self.retriever.bank.sha256,
            "retrieval": retrieval.to_dict(),
            "value_fixes": fixes,
            "latency_ms": latency_ms,
        }
        return ConfigOutput(sql, raw, [call], {**details, "fewshot": fewshot})
