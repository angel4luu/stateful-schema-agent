"""Cliente común del modelo: decodificación fija, tokens, coste y reintentos (FR-012, FR-014, FR-020, R4, R5)."""

from __future__ import annotations

import os
import time
import tomllib
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from schema_agent.models import LLMCall, Retry
from schema_agent.paths import ARTEFACTO

PRECIOS = ARTEFACTO / "config" / "precios.toml"
ENV_FILE = ARTEFACTO.parent / ".env"
RETRY_WAITS_S = (2, 4, 8, 16, 32)
DEFAULT_DECODING = {"temperature": 0.0, "top_p": 1.0, "candidate_count": 1, "max_output_tokens": 1024}


class MissingApiKey(Exception):
    pass


class TransientError(Exception):
    """Fallo transitorio del proveedor (límite de uso, 5xx, tiempo de espera)."""


class RetriesExhausted(Exception):
    def __init__(self, retries: list[Retry], last: Exception):
        super().__init__(f"reintentos agotados ({len(retries)}): {last}")
        self.retries = retries
        self.last = last


class UnknownPrice(Exception):
    pass


class BudgetExceeded(Exception):
    """La llamada podría superar el límite de gasto: no se hace (FR-010, SC-006)."""

    def __init__(self, spent: float, upper: float, budget: float):
        super().__init__(f"gastado {spent:.6f} USD + cota de la llamada {upper:.6f} USD > límite {budget:.6f} USD")
        self.spent = spent
        self.upper = upper
        self.budget = budget


class ContextOverflow(Exception):
    """La entrada supera la ventana de contexto del modelo; no se trunca ni se llama al modelo (R5)."""

    def __init__(self, tokens: int, window: int):
        super().__init__(f"entrada de {tokens} tokens > ventana de {window}")
        self.tokens = tokens
        self.window = window


def load_api_key(env_file: Path = ENV_FILE) -> str:
    """Lee GEMINI_API_KEY del entorno o de `../.env`; nunca la escribe en registros."""
    from dotenv import dotenv_values

    key = os.environ.get("GEMINI_API_KEY") or (
        dotenv_values(env_file).get("GEMINI_API_KEY") if env_file.exists() else None
    )
    if not key:
        raise MissingApiKey(f"falta GEMINI_API_KEY (en el entorno o en {env_file.name} de la raíz del repositorio)")
    return key


def load_prices(path: Path = PRECIOS) -> dict[str, dict]:
    with open(path, "rb") as f:
        return tomllib.load(f).get("modelos", {})


def cost_usd(model: str, input_tokens: int, output_tokens: int, prices: dict[str, dict] | None = None) -> float:
    prices = load_prices() if prices is None else prices
    if model not in prices:
        raise UnknownPrice(f"sin precio para el modelo {model} en config/precios.toml")
    p = prices[model]
    return (input_tokens * p["input_usd_per_mtok"] + output_tokens * p["output_usd_per_mtok"]) / 1_000_000


@dataclass
class RawResponse:
    """Lo que devuelve un proveedor en una llamada, antes de calcular el coste."""

    text: str
    model_version: str
    input_tokens: int
    output_tokens: int
    finish_reason: str = ""  # p. ej., STOP o MAX_TOKENS (respuesta cortada por el límite de salida)


@dataclass
class LLMClient(ABC):
    model: str
    decoding: dict = field(default_factory=lambda: dict(DEFAULT_DECODING))
    sleep: Callable[[float], None] = time.sleep
    prices: dict[str, dict] | None = None
    budget_usd: float | None = None  # límite de gasto; None = sin límite (solo pruebas)
    spent_usd: float = 0.0  # gasto acumulado de la ejecución

    @abstractmethod
    def count_tokens(self, prompt: str) -> int: ...

    @abstractmethod
    def _call(self, prompt: str) -> RawResponse:
        """Una llamada al proveedor; lanza TransientError ante fallos transitorios."""

    def context_window(self) -> int | None:
        return None

    def max_call_cost_usd(self, input_tokens: int) -> float:
        """Cota superior del coste de una llamada (para el límite de gasto, R4)."""
        return cost_usd(self.model, input_tokens, int(self.decoding.get("max_output_tokens", 0)), self.prices)

    def _with_retries(self, fn: Callable[[], object], retries: list[Retry]):
        """Llama a `fn` reintentando los fallos transitorios con esperas crecientes; anota cada reintento."""
        while True:
            try:
                return fn()
            except TransientError as e:
                if len(retries) >= len(RETRY_WAITS_S):
                    raise RetriesExhausted(retries, e) from e
                wait = RETRY_WAITS_S[len(retries)]
                retries.append(Retry(error=str(e)[:300], wait_s=wait))
                self.sleep(wait)

    def count_tokens_retrying(self, prompt: str) -> int:
        """`count_tokens` con los mismos reintentos que la generación (para la estimación previa, T049)."""
        return self._with_retries(lambda: self.count_tokens(prompt), [])

    def check_before_call(self, prompt: str, retries: list[Retry] | None = None) -> int:
        """Cuenta los tokens de la entrada (sin coste) y comprueba la ventana de contexto y el límite de gasto."""
        retries = [] if retries is None else retries
        tokens = self._with_retries(lambda: self.count_tokens(prompt), retries)
        window = self._with_retries(self.context_window, retries)
        if window is not None and tokens > window:
            raise ContextOverflow(tokens, window)
        if self.budget_usd is not None:
            upper = self.max_call_cost_usd(tokens)
            if self.spent_usd + upper > self.budget_usd:
                raise BudgetExceeded(self.spent_usd, upper, self.budget_usd)
        return tokens

    def generate(self, prompt: str) -> tuple[str, LLMCall]:
        retries: list[Retry] = []
        self.check_before_call(prompt, retries)
        timing: dict[str, float] = {}

        def timed_call() -> RawResponse:
            timing["start"] = time.monotonic()  # la latencia es la del intento que responde
            return self._call(prompt)

        raw = self._with_retries(timed_call, retries)
        call = LLMCall(
            model=self.model,
            model_version=raw.model_version,
            input_tokens=raw.input_tokens,
            output_tokens=raw.output_tokens,
            latency_s=time.monotonic() - timing["start"],
            cost_usd=cost_usd(self.model, raw.input_tokens, raw.output_tokens, self.prices),
            retries=retries,
            finish_reason=raw.finish_reason,
        )
        self.spent_usd += call.cost_usd
        return raw.text, call

    def decoding_record(self) -> dict:
        """Parámetros de decodificación tal como se registran en run.json (FR-012)."""
        return dict(self.decoding)


def make_client(model: str, dialogues=None) -> LLMClient:
    """Único punto de creación del cliente: precio y ajustes del modelo desde config/precios.toml (leído una vez).
    `simulado` responde con el SQL de referencia de `dialogues`; ARNES_SIMULADO_LATENCIA_S fija su espera por
    llamada, para que las pruebas e2e vean el avance."""
    prices = load_prices()
    if model not in prices:
        raise UnknownPrice(f"sin precio para el modelo {model} en config/precios.toml")
    if model == "simulado":
        from schema_agent.llm.fake import FakeClient

        return FakeClient.with_gold(
            dialogues or [], prices=prices, latency_s=float(os.environ.get("ARNES_SIMULADO_LATENCIA_S", "0"))
        )
    from schema_agent.llm.gemini import GeminiClient

    entry = prices[model]
    client = GeminiClient(model=model, prices=prices, thinking_budget=entry.get("thinking_budget"))
    if "max_output_tokens" in entry:
        client.decoding["max_output_tokens"] = entry["max_output_tokens"]
    return client
