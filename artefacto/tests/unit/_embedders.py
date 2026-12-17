"""Deterministic embeddings for tests; never contacts a provider."""

from collections.abc import Sequence

from schema_agent.posthoc.embeddings import normalized


class FixedEmbedder:
    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self.vectors = vectors
        self.requested: list[tuple[str, str]] = []

    def embed(self, texts: Sequence[str], task: str) -> list[list[float]]:
        self.requested.extend((task, text) for text in texts)
        return [normalized(self.vectors[text]) for text in texts]
