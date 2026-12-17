"""Puerta del analizador (FR-007, SC-002): `SqlElementExtractor` analiza ≥ 99 % de las referencias de *train*."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib.metadata import version
from typing import Any

from schema_agent.data.schema import DbSchema
from schema_agent.models import Dialogue
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.types import ParseStatus

THRESHOLD_PCT = 99.0


@dataclass(frozen=True, slots=True)
class ParseFailure:
    db_id: str
    dialogue_index: int
    turn: int
    sql: str
    error: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "db_id": self.db_id,
            "dialogue_index": self.dialogue_index,
            "turn": self.turn,
            "sql": self.sql,
            "error": self.error,
        }


@dataclass(frozen=True, slots=True)
class ParserCheck:
    """Resultado de analizar todas las referencias de un *split* con el extractor del estado."""

    split: str
    source_sha256: str
    total: int
    parsed: int
    failures: tuple[ParseFailure, ...]

    @property
    def pct(self) -> float:
        return 100.0 * self.parsed / self.total if self.total else 0.0

    @property
    def passed(self) -> bool:
        return self.total > 0 and self.pct >= THRESHOLD_PCT

    @classmethod
    def run(
        cls, dialogues: Iterable[Dialogue], schema_of: Callable[[str], DbSchema], source_sha256: str
    ) -> ParserCheck:
        extractors: dict[str, SqlElementExtractor] = {}
        split, total, failures = "train", 0, []
        for d in dialogues:
            split = d.split
            ex = extractors.setdefault(d.db_id, SqlElementExtractor(schema_of(d.db_id)))
            for turn, sql in enumerate(d.gold_sql, start=1):
                total += 1
                e = ex.extract(sql)
                if e.parse_status is not ParseStatus.OK:
                    failures.append(ParseFailure(d.db_id, d.index, turn, sql, e.error or e.parse_status.value))
        return cls(split, source_sha256, total, total - len(failures), tuple(failures))

    def to_dict(self) -> dict[str, Any]:
        return {
            "split": self.split,
            "source_sha256": self.source_sha256,
            "sqlglot_version": version("sqlglot"),
            "threshold_pct": THRESHOLD_PCT,
            "total": self.total,
            "parsed": self.parsed,
            "pct": round(self.pct, 4),
            "passed": self.passed,
            "failures": [f.to_dict() for f in self.failures],
        }
