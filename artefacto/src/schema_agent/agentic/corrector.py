"""Instrucción de corrección (R2, FR-005): el *prompt* de generación del turno seguido de un bloque fijo.

El bloque es el mismo para A-min y A-min-estado; así la corrección ve el mismo esquema, historial y, en A-min-estado,
el mismo bloque de estado que la generación, y los dos brazos agénticos solo difieren en lo que difieren A0 y C-min.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from schema_agent.agentic.types import CorrectionTrigger

DEFAULT_PATH = Path(__file__).parent / "prompts" / "correccion.txt"
MARKERS = ("{first_sql}", "{trigger}", "{message}")
# Margen, en tokens, para el SQL del primer intento y el mensaje en las cotas de gasto (reserva y estimación).
CORRECTION_ALLOWANCE_TOKENS = 512
SEPARATOR = "\n\n"
_MARKER_RE = re.compile("|".join(re.escape(m) for m in MARKERS))


@dataclass(frozen=True, slots=True)
class CorrectionPrompt:
    template: str
    sha256: str = field(init=False)

    def __post_init__(self) -> None:
        if missing := [m for m in MARKERS if m not in self.template]:
            raise ValueError(f"faltan marcadores en la instrucción de corrección: {missing}")
        object.__setattr__(self, "sha256", hashlib.sha256(self.template.encode("utf-8")).hexdigest())

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH) -> CorrectionPrompt:
        return cls(path.read_text(encoding="utf-8"))

    def _block(self, first_sql: str, trigger: str, message: str) -> str:
        # Sustitución en un solo paso: las llaves del SQL o del mensaje se conservan literalmente.
        values = {"{first_sql}": first_sql, "{trigger}": trigger, "{message}": message}
        return _MARKER_RE.sub(lambda m: values[m.group(0)], self.template)

    def build(self, generation_prompt: str, first_sql: str, trigger: CorrectionTrigger, message: str) -> str:
        return generation_prompt + SEPARATOR + self._block(first_sql, trigger.value, message)

    def empty_block(self) -> str:
        """El bloque con marcadores vacíos y la etiqueta de disparo más larga (para las cotas, junto con
        `CORRECTION_ALLOWANCE_TOKENS`)."""
        return self._block("", max((t.value for t in CorrectionTrigger), key=len), "")
