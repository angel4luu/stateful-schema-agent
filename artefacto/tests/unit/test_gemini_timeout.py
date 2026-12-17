"""El cliente Gemini fija un tiempo máximo por petición (T049: una llamada colgada detuvo la confirmación)."""

from __future__ import annotations

import pytest

from schema_agent.llm import gemini
from schema_agent.llm.client import TransientError
from schema_agent.llm.gemini import REQUEST_TIMEOUT_MS, GeminiClient


def test_client_created_with_request_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    from google import genai

    seen: dict = {}

    class FakeGenai:
        def __init__(self, **kw: object) -> None:
            seen.update(kw)

    monkeypatch.setattr(genai, "Client", FakeGenai)
    GeminiClient(model="gemini-2.5-flash-lite", api_key="k")._client  # noqa: B018
    assert seen["http_options"].timeout == REQUEST_TIMEOUT_MS
    assert 0 < REQUEST_TIMEOUT_MS <= 120_000


@pytest.mark.parametrize("name", ["ReadTimeout", "WriteTimeout", "PoolTimeout", "ConnectTimeout"])
def test_timeouts_are_transient(name: str) -> None:
    exc = type(name, (Exception,), {})
    with pytest.raises(TransientError), gemini._transient_errors():
        raise exc()
