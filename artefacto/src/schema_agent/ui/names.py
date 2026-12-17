"""Nombres de la tesis para las configuraciones y los datos de una ejecución.

Los identificadores del artefacto no cambian; la interfaz muestra además el código de la tesis
(`latex/tesis/nombres.tex`, anexo C). Una prueba comprueba que ambos coinciden.
"""

from __future__ import annotations

from schema_agent.models import Run

THESIS_NAMES: dict[str, str] = {
    "P": "D",
    "A0": "D+S",
    "B1-min": "D+El",
    "B2-min": "D+M",
    "C-min": "D+E",
    "A-min": "Ag",
    "A-min-estado": "Ag+E1",
    "A-min-estado-col": "Ag+E2",
    "A": "Ag*",
    "C": "Ag*+E",
    "R": "R",
}
VARIANTS = {"A-min-estado-col-r": "Ag+E2+R", "A-min-estado-col-ej": "Ag+E2+Ej"}  # iteraciones 4 y 5


def thesis_name(config: str) -> str | None:
    """Código de la tesis; None si la configuración es una variante exploratoria sin nombre propio."""
    if config in THESIS_NAMES:
        return THESIS_NAMES[config]
    for prefix, name in VARIANTS.items():
        suffix = config.removeprefix(prefix)
        if suffix != config and suffix.isdigit():
            return f"{name} (V{suffix})"
    return None


def display_name(config: str) -> str:
    return thesis_name(config) or config


def dataset_label(run: Run) -> str:
    """Conjunto de datos de la ejecución, según la raíz registrada en `run.json`."""
    root, level = run.data.get("root", ""), run.data.get("level", "")
    if "ehrseqsql" in root:
        return "EHR-SeqSQL"
    name = "CoSQL" if "cosql" in root else "SParC"
    size = level or next((n for n in ("n20", "n50", "n100") if root.endswith(f"/{n}")), "")
    return f"{name} · ≈ {size.removeprefix('n')} tablas por base" if size else name
