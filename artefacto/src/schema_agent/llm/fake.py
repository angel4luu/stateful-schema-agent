"""Cliente simulado (modelo `simulado`): determinista, sin red, para pruebas e interfaz (SC-009)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from schema_agent.llm.client import LLMClient, RawResponse, TransientError

FIXED_SQL = "SELECT 1"


@dataclass
class FakeClient(LLMClient):
    """Respuestas deterministas.

    - `answers`: pregunta → SQL. Se responde con el SQL de la pregunta que aparece más tarde en el prompt
      (en P, la pregunta actual va al final). Sin coincidencia, devuelve `fixed_sql`.
    - `latency_s`: espera simulada por llamada.
    - `fail_times`: número de fallos transitorios antes de cada respuesta correcta (por llamada).
    - `context_limit`: ventana de contexto simulada, en tokens.
    """

    answers: dict[str, str] = field(default_factory=dict)
    fixed_sql: str = FIXED_SQL
    latency_s: float = 0.0
    fail_times: int = 0
    context_limit: int | None = 1_000_000
    model_version: str = "simulado-1"
    _pending_failures: int = field(default=0, init=False, repr=False)
    calls: int = field(default=0, init=False)

    @staticmethod
    def tokens(text: str) -> int:
        return max(1, len(text) // 4)

    def count_tokens(self, prompt: str) -> int:
        return self.tokens(prompt)

    def context_window(self) -> int | None:
        return self.context_limit

    def pick(self, prompt: str) -> str:
        best, pos = None, -1
        for q, sql in self.answers.items():
            p = prompt.rfind(q)
            if p > pos or (p == pos and best is not None and len(q) > len(best[0])):
                best, pos = (q, sql), p
        return best[1] if best and pos >= 0 else self.fixed_sql

    def _call(self, prompt: str) -> RawResponse:
        if self._pending_failures == 0 and self.fail_times:
            self._pending_failures = self.fail_times
        if self._pending_failures > 0:
            self._pending_failures -= 1
            if self._pending_failures == 0:
                self._pending_failures = -1  # la siguiente llamada responde
            raise TransientError("429 simulado")
        self._pending_failures = 0
        if self.latency_s:
            time.sleep(self.latency_s)
        self.calls += 1
        sql = self.pick(prompt)
        text = f"```sql\n{sql}\n```"
        return RawResponse(
            text=text,
            model_version=self.model_version,
            input_tokens=self.tokens(prompt),
            output_tokens=self.tokens(text),
        )

    @classmethod
    def with_gold(cls, dialogues, **kwargs) -> FakeClient:
        """Responde con el SQL de referencia de cada pregunta de los diálogos dados."""
        answers = {q: g for d in dialogues for q, g in zip(d.questions, d.gold_sql, strict=False)}
        return cls(model="simulado", answers=answers, **kwargs)
