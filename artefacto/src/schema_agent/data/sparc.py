"""Carga de SParC desde la copia local, sin modificarla (FR-003)."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from schema_agent.models import Dialogue, Split
from schema_agent.paths import ARTEFACTO

DEFAULT_ROOT = ARTEFACTO.parent / "datos_externos" / "sparc" / "extraido" / "sparc"


def sparc_root(root: Path | str | None = None) -> Path:
    return Path(root) if root else DEFAULT_ROOT


def split_path(split: Split, root: Path | str | None = None) -> Path:
    return sparc_root(root) / f"{split}.json"


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def db_path(db_id: str, root: Path | str | None = None) -> Path:
    return sparc_root(root) / "database" / db_id / f"{db_id}.sqlite"


def load_dialogues(split: Split, root: Path | str | None = None) -> list[Dialogue]:
    with open(split_path(split, root), encoding="utf-8") as f:
        raw = json.load(f)
    return [
        Dialogue(
            split=split,
            index=i,
            db_id=d["database_id"],
            questions=[t["utterance"] for t in d["interaction"]],
            gold_sql=[t["query"] for t in d["interaction"]],
        )
        for i, d in enumerate(raw)
    ]


@lru_cache(maxsize=4)
def _tables(path: str) -> dict[str, dict]:
    with open(path, encoding="utf-8") as f:
        return {e["db_id"]: e for e in json.load(f)}


def load_tables(root: Path | str | None = None) -> dict[str, dict]:
    """`tables.json` indexado por `db_id`."""
    return _tables(str(sparc_root(root) / "tables.json"))
