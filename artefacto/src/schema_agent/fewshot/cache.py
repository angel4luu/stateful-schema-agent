"""Read-only embedding cache for runs and estimates (007, R2)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from schema_agent.posthoc.embeddings import CachedEmbedder


class CacheOnlyEmbedder:
    def __init__(self, path: Path, missing_command: str = "fewshot-bank") -> None:
        self.missing_command = missing_command
        self._cache: dict[str, list[float]] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self._cache[row["key"]] = row["v"]

    def embed(self, texts: Sequence[str], task: str) -> list[list[float]]:
        keys = [CachedEmbedder._key(text, task) for text in texts]
        if any(key not in self._cache for key in keys):
            raise RuntimeError(f"embedding cache miss; run {self.missing_command} first")
        return [self._cache[key] for key in keys]
