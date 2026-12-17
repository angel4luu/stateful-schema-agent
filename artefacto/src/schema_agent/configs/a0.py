"""Configuración A0: P v2 literal + el SQL predicho del turno anterior (R4; línea base de S2).

Una llamada por turno, sin herramientas, ejemplos ni reintento. Su *prompt* es el de P con una sección más, de modo que
A0 → B1-min aísla el bloque de estado.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from schema_agent.configs.base import Configuration, register
from schema_agent.configs.p import NONE, extract_sql, numbered
from schema_agent.llm.client import LLMClient
from schema_agent.models import ConfigOutput, TurnInput

TEMPLATE_PATH = Path(__file__).parent / "prompts" / "a0.txt"


def previous_sql(ti: TurnInput) -> str:
    """SQL_t−1 predicho, o «(none)» en el turno 1 o si el turno anterior no produjo SQL."""
    last = ti.previous_predicted_sql[-1].strip() if ti.previous_predicted_sql else ""
    return last or NONE


@register("A0")
class ConfigA0(Configuration):
    name = "A0"
    version = "1"
    label = "A0"
    description = "P + SQL predicho del turno anterior (línea base de S2)"
    sprint = "S2"
    uses_predicted_sql = True
    params_sha256 = ""  # A0 no usa config/estado.toml

    def __init__(self, client: LLMClient):
        self.client = client
        self.template = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.prompt_sha256 = hashlib.sha256(self.template.encode("utf-8")).hexdigest()

    def start_dialogue(self, db_id: str) -> None:
        """A0 no guarda estado entre turnos."""

    def build_prompt(self, ti: TurnInput) -> str:
        return self.template.format(
            schema=ti.schema_ddl,
            previous_questions=numbered(ti.previous_questions),
            previous_sql=previous_sql(ti),
            question=ti.question,
        )

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        text, call = self.client.generate(self.build_prompt(turn_input))
        return ConfigOutput(sql=extract_sql(text), raw_response=text, llm_calls=[call])
