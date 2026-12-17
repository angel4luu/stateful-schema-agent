"""Fixtures compartidas de las pruebas del arnés."""

from pathlib import Path

import pytest

ARTEFACTO = Path(__file__).resolve().parents[1]
SPARC_ROOT = ARTEFACTO.parent / "datos_externos" / "sparc" / "extraido" / "sparc"


@pytest.fixture(scope="session")
def artefacto_root() -> Path:
    return ARTEFACTO


@pytest.fixture(scope="session")
def sparc_root() -> Path:
    """Copia local de SParC; las pruebas que la usan se omiten si no está descargada."""
    if not (SPARC_ROOT / "train.json").is_file():
        pytest.skip(f"SParC no está en {SPARC_ROOT}")
    return SPARC_ROOT
