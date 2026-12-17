"""Configuración P: el piso sin ayudas (FR-001, R9). Una llamada por turno con preguntas previas, pregunta y esquema."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from schema_agent.configs.base import Configuration, register
from schema_agent.llm.client import LLMClient
from schema_agent.models import ConfigOutput, TurnInput

TEMPLATE_PATH = Path(__file__).parent / "prompts" / "p.txt"
NONE = "(none)"
_FENCE = re.compile(r"```[ \t]*([A-Za-z]*)[ \t]*\n?(.*?)```", re.DOTALL)


def extract_sql(text: str) -> str:
    """Primer bloque de código (preferentemente ```sql) o, si no hay, el texto completo; sin `;` final."""
    blocks = _FENCE.findall(text or "")
    if blocks:
        sql_blocks = [b for lang, b in blocks if lang.lower() == "sql"]
        body = (sql_blocks or [b for _, b in blocks])[0]
    else:
        body = text or ""
    return body.strip().rstrip(";").strip()


def numbered(questions: list[str]) -> str:
    """Preguntas anteriores numeradas, o «(none)» en el turno 1 (mismo texto en P, A0 y las configuraciones de S2)."""
    return "\n".join(f"{i}. {q}" for i, q in enumerate(questions, start=1)) or NONE


@register("P")
class ConfigP(Configuration):
    name = "P"
    version = "2"  # v2: línea de estilo Spider (JOIN, sin alias de columnas), T070
    label = "P"
    description = "piso: una llamada por turno, sin ejemplos ni herramientas"
    sprint = "S1"

    def __init__(self, client: LLMClient):
        self.client = client
        self.template = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.prompt_sha256 = hashlib.sha256(self.template.encode("utf-8")).hexdigest()

    def start_dialogue(self, db_id: str) -> None:
        """P no guarda estado entre turnos."""

    def build_prompt(self, ti: TurnInput) -> str:
        return self.template.format(
            schema=ti.schema_ddl, previous_questions=numbered(ti.previous_questions), question=ti.question
        )

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        text, call = self.client.generate(self.build_prompt(turn_input))
        return ConfigOutput(sql=extract_sql(text), raw_response=text, llm_calls=[call])
