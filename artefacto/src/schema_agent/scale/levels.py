"""Niveles de ampliación del esquema y raíz de datos de cada nivel (005, R1; data-model.md, «Level»).

Cada nivel es una raíz con el formato de la copia de SParC; `original` es la copia misma. Los totales cuentan las
tablas originales de la base (spec, aclaraciones del 2026-12-02: unas 20, 50 y 100 tablas por base).
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from schema_agent.data.sparc import DEFAULT_ROOT
from schema_agent.paths import ARTEFACTO

ENLARGED_ROOT = ARTEFACTO.parent / "datos_externos" / "sparc_ampliado"


class Level(StrEnum):
    original = "original"
    n20 = "n20"
    n50 = "n50"
    n100 = "n100"


_TOTALS: dict[Level, int] = {Level.n20: 20, Level.n50: 50, Level.n100: 100}


def total_tables(level: Level | str) -> int | None:
    """Tablas totales por base del nivel; `None` en el nivel original (sin ampliar)."""
    return _TOTALS.get(Level(level))


def data_root(level: Level | str) -> Path:
    """Raíz de datos del nivel (un nivel desconocido es `ValueError`)."""
    lv = Level(level)
    return DEFAULT_ROOT if lv is Level.original else ENLARGED_ROOT / lv.value
