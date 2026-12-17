"""`ScriptedClient`: cliente simulado que devuelve una cola fija de respuestas, una por llamada (004, T005).

A diferencia de `FakeClient`, que responde según la pregunta del *prompt*, sirve para guionizar el primer intento y la
corrección de un turno agéntico. Registra los *prompts* recibidos para comprobar qué ve cada llamada.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from schema_agent.llm.client import RawResponse
from schema_agent.llm.fake import FakeClient


@dataclass
class ScriptedClient(FakeClient):
    script: list[str] = field(default_factory=list)
    prompts: list[str] = field(default_factory=list)

    def _call(self, prompt: str) -> RawResponse:
        assert self.calls < len(self.script), f"guion agotado tras {self.calls} llamadas"
        text = self.script[self.calls]
        self.calls += 1
        self.prompts.append(prompt)
        return RawResponse(
            text=text,
            model_version=self.model_version,
            input_tokens=self.tokens(prompt),
            output_tokens=self.tokens(text),
        )
