"""Rutas del artefacto, definidas una sola vez."""

from __future__ import annotations

import os
from pathlib import Path

ARTEFACTO = Path(__file__).resolve().parents[2]
# ARNES_RUNS_DIR y ARNES_RESULTADOS_DIR solo los usan las pruebas e2e (carpetas temporales)
RUNS = Path(os.environ.get("ARNES_RUNS_DIR") or ARTEFACTO / "runs")
RESULTADOS = Path(os.environ.get("ARNES_RESULTADOS_DIR") or ARTEFACTO / "resultados")
MUESTRAS = RESULTADOS / "muestras"
