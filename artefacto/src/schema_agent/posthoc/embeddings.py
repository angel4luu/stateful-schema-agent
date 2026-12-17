"""Candidatas por similitud de *embeddings* (005, R15): misma interfaz que `LexicalCandidates`.

El texto de cada tabla es su nombre y los de sus columnas, sin contenido de la base. Los vectores se guardan en una
caché en disco (ignorada por git) y el gasto se acota antes de cada llamada.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol

from schema_agent.data.schema import DbSchema
from schema_agent.llm.client import RETRY_WAITS_S, BudgetExceeded, cost_usd, load_api_key
from schema_agent.llm.gemini import REQUEST_TIMEOUT_MS

MODEL = "gemini-embedding-001"
DIMENSIONS = 768
BATCH = 100
QUERY = "RETRIEVAL_QUERY"
DOCUMENT = "RETRIEVAL_DOCUMENT"


class Embedder(Protocol):
    def embed(self, texts: Sequence[str], task: str) -> list[list[float]]: ...


def table_text(table: str, columns: Sequence[str]) -> str:
    words = table.replace("__", " ").replace("_", " ")
    return f"{words}: {', '.join(c.replace('_', ' ') for c in columns)}"


def normalized(v: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class CachedEmbedder:
    """Caché en disco y límite de gasto sobre una función que llama al proveedor.

    La cota de *tokens* es de un *token* por cada dos caracteres (holgada para nombres y preguntas en inglés), porque la
    API de *embeddings* no devuelve el consumo; `spent_usd` es por tanto una cota superior, no la factura.
    """

    def __init__(
        self,
        call: Callable[[Sequence[str], str], list[list[float]]],
        cache: Path,
        budget_usd: float,
        prices: dict[str, dict[str, Any]] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        import time

        self._call = call
        self._path = cache
        self._prices = prices
        self._sleep = sleep or time.sleep
        self.budget_usd = budget_usd
        self.spent_usd = 0.0
        self.texts_sent = 0
        self._cache: dict[str, list[float]] = {}
        if cache.exists():
            for line in cache.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self._cache[row["key"]] = row["v"]

    @staticmethod
    def _key(text: str, task: str) -> str:
        return hashlib.sha256(f"{MODEL}|{DIMENSIONS}|{task}|{text}".encode()).hexdigest()

    def _send(self, texts: Sequence[str], task: str) -> list[list[float]]:
        upper = cost_usd(MODEL, sum(len(t) // 2 + 1 for t in texts), 0, self._prices)
        if self.spent_usd + upper > self.budget_usd:
            raise BudgetExceeded(self.spent_usd, upper, self.budget_usd)
        for wait in (*RETRY_WAITS_S, 60, 60, None):
            try:
                vectors = self._call(texts, task)
                break
            except Exception as e:  # límite de uso o red; el último intento propaga
                if wait is None or type(e).__name__ == "MissingApiKey":
                    raise
                self._sleep(wait)
        self.spent_usd += upper
        self.texts_sent += len(texts)
        return vectors

    def embed(self, texts: Sequence[str], task: str) -> list[list[float]]:
        missing = list(dict.fromkeys(t for t in texts if self._key(t, task) not in self._cache))
        self._path.parent.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(missing), BATCH):
            batch = missing[i : i + BATCH]
            with self._path.open("a", encoding="utf-8") as f:
                for text, v in zip(batch, self._send(batch, task), strict=True):
                    key = self._key(text, task)
                    self._cache[key] = normalized(v)
                    f.write(json.dumps({"key": key, "v": self._cache[key]}) + "\n")
        return [self._cache[self._key(t, task)] for t in texts]


def gemini_call(api_key: str | None = None) -> Callable[[Sequence[str], str], list[list[float]]]:
    client: Any = None

    def call(texts: Sequence[str], task: str) -> list[list[float]]:
        nonlocal client
        from google import genai
        from google.genai import types

        if client is None:
            client = genai.Client(
                api_key=api_key or load_api_key(), http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
            )
        resp = client.models.embed_content(
            model=MODEL,
            contents=list(texts),
            config=types.EmbedContentConfig(task_type=task, output_dimensionality=DIMENSIONS),
        )
        return [list(e.values) for e in resp.embeddings]

    return call


class EmbeddingCandidates:
    """Las `k` tablas de mayor similitud coseno. `context` antepone texto a la pregunta (variante con historial).

    La puntuación que se devuelve es la posición invertida (k, k−1, …), porque la vista solo usa el orden.
    """

    def __init__(self, embedder: Embedder) -> None:
        self._embedder = embedder
        self.context: Sequence[str] = ()

    def query_text(self, question: str) -> str:
        return " ".join([*self.context, question])

    def prefetch(self, queries: Sequence[str]) -> None:
        """Calcula de una vez (por lotes) los vectores de las preguntas que se van a usar."""
        self._embedder.embed(list(queries), QUERY)

    def candidates(self, question: str, schema: DbSchema, k: int) -> list[tuple[str, int]]:
        tables = list(schema.tables)
        docs = self._embedder.embed([table_text(t, schema.columns[t]) for t in tables], DOCUMENT)
        query = self._embedder.embed([self.query_text(question)], QUERY)[0]
        scores = {t: sum(a * b for a, b in zip(query, v, strict=True)) for t, v in zip(tables, docs, strict=True)}
        best = sorted(tables, key=lambda t: (-scores[t], t))[:k]
        return [(t, k - i) for i, t in enumerate(best)]
