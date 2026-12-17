"""Doble guionizado del cliente (004, T005)."""

import pytest

from fixtures.scripted import ScriptedClient


def test_returns_queue_in_order_and_records_prompts() -> None:
    client = ScriptedClient(model="simulado", script=["```sql\nSELECT 1\n```", "SELECT 2"])
    text1, call1 = client.generate("primero")
    text2, call2 = client.generate("segundo")
    assert (text1, text2) == ("```sql\nSELECT 1\n```", "SELECT 2")
    assert client.prompts == ["primero", "segundo"]
    assert call1.input_tokens == ScriptedClient.tokens("primero")
    assert call2.cost_usd >= 0
    assert client.spent_usd == pytest.approx(call1.cost_usd + call2.cost_usd)


def test_raises_when_queue_is_exhausted() -> None:
    client = ScriptedClient(model="simulado", script=["SELECT 1"])
    client.generate("uno")
    with pytest.raises(AssertionError, match="guion agotado"):
        client.generate("dos")
