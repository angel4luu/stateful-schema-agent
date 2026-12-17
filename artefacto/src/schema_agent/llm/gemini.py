"""Cliente Gemini sobre `google-genai` (R3)."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cached_property

from schema_agent.llm.client import LLMClient, RawResponse, TransientError, load_api_key

TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
REQUEST_TIMEOUT_MS = 60_000  # sin tope, una petición sin respuesta detuvo la confirmación (T049); se reintenta
_TIMEOUTS = {"ReadTimeout", "WriteTimeout", "PoolTimeout", "ConnectTimeout", "ConnectError", "RemoteProtocolError"}


@dataclass
class GeminiClient(LLMClient):
    """`thinking_budget`: presupuesto de razonamiento interno; se fija en el mínimo permitido al elegir el modelo.
    Los tokens de razonamiento se cuentan como salida."""

    thinking_budget: int | None = None
    api_key: str | None = field(default=None, repr=False)

    _genai: object = field(default=None, init=False, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    @property
    def _client(self):
        """Un único cliente por instancia, creado bajo un candado: el conteo de tokens se hace en paralelo y un
        cliente duplicado, al recogerse como basura, cerraría la conexión compartida."""
        if self._genai is None:
            with self._lock:
                if self._genai is None:
                    from google import genai
                    from google.genai import types

                    self._genai = genai.Client(
                        api_key=self.api_key or load_api_key(),
                        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
                    )
        return self._genai

    def generation_config(self):
        from google.genai import types

        kw = {k: v for k, v in self.decoding.items() if v is not None}
        if self.thinking_budget is not None:
            kw["thinking_config"] = types.ThinkingConfig(thinking_budget=self.thinking_budget)
        return types.GenerateContentConfig(**kw)

    def decoding_record(self) -> dict:
        d = super().decoding_record()
        if self.thinking_budget is not None:
            d["thinking_budget"] = self.thinking_budget
        return d

    def count_tokens(self, prompt: str) -> int:
        with _transient_errors():
            return int(self._client.models.count_tokens(model=self.model, contents=prompt).total_tokens or 0)

    @cached_property
    def _context_window(self) -> int | None:
        with _transient_errors():
            return self._client.models.get(model=self.model).input_token_limit

    def context_window(self) -> int | None:
        return self._context_window

    def _call(self, prompt: str) -> RawResponse:
        with _transient_errors():
            resp = self._client.models.generate_content(
                model=self.model, contents=prompt, config=self.generation_config()
            )
        u = resp.usage_metadata
        out = (u.candidates_token_count or 0) + (u.thoughts_token_count or 0) if u else 0
        finish = resp.candidates[0].finish_reason if resp.candidates else None
        return RawResponse(
            text=resp.text or "",
            model_version=resp.model_version or self.model,
            input_tokens=(u.prompt_token_count or 0) if u else 0,
            output_tokens=out,
            finish_reason=getattr(finish, "name", None) or str(finish or ""),
        )


@contextmanager
def _transient_errors():
    """Convierte los fallos transitorios del proveedor (límite de uso, 5xx, red) en TransientError."""
    from google.genai import errors

    try:
        yield
    except errors.APIError as e:
        if getattr(e, "code", None) in TRANSIENT_CODES:
            raise TransientError(f"{e.code}: {getattr(e, 'message', '') or e}") from e
        raise
    except Exception as e:  # tiempos de espera y cortes de red de httpx
        if type(e).__name__ in _TIMEOUTS:
            raise TransientError(type(e).__name__) from e
        raise


def list_models(api_key: str | None = None) -> list[dict]:
    """Modelos con `generateContent` disponibles para la clave (para fijar el modelo, R3)."""
    from google import genai

    client = genai.Client(api_key=api_key or load_api_key())
    out = []
    for m in client.models.list():
        actions = m.supported_actions or []
        if "generateContent" in actions:
            out.append(
                {
                    "name": (m.name or "").removeprefix("models/"),
                    "version": m.version,
                    "input_token_limit": m.input_token_limit,
                    "output_token_limit": m.output_token_limit,
                    "thinking": m.thinking,
                }
            )
    return out
