"""Coste por llamada y estimación previa (T029, R4)."""

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.harness.estimate import OUTPUT_MARGIN, estimate
from schema_agent.llm.client import cost_usd, load_prices
from schema_agent.llm.fake import FakeClient
from schema_agent.models import Dialogue

PRICES = {"simulado": {"input_usd_per_mtok": 0.10, "output_usd_per_mtok": 0.40}}


def test_cost_per_call_uses_prices_file():
    p = load_prices()["simulado"]
    assert cost_usd("simulado", 1_000_000, 0) == pytest.approx(p["input_usd_per_mtok"])
    assert cost_usd("simulado", 0, 1_000_000) == pytest.approx(p["output_usd_per_mtok"])
    assert cost_usd("simulado", 2000, 500, PRICES) == pytest.approx((2000 * 0.10 + 500 * 0.40) / 1e6)


def test_generate_reports_cost_of_call():
    c = FakeClient(model="simulado", prices=PRICES)
    _, call = c.generate("x" * 400)
    assert call.cost_usd == pytest.approx(cost_usd("simulado", call.input_tokens, call.output_tokens, PRICES))


def test_estimate_counts_input_and_uses_gold_length_times_margin(sparc_root):
    d = Dialogue(
        "train",
        0,
        "concert_singer",
        ["How many singers?", "And their names?"],
        ["SELECT count(*) FROM singer", "SELECT name FROM singer"],
    )
    client = FakeClient(model="simulado", prices=PRICES)
    config = ConfigP(client=client)
    e = estimate(config, client, [d], sparc_root)
    assert e.turns == 2
    assert e.input_tokens > 0 and e.output_tokens == round(sum(client.tokens(g) for g in d.gold_sql) * OUTPUT_MARGIN)
    assert e.usd == pytest.approx(cost_usd("simulado", e.input_tokens, e.output_tokens, PRICES))
    max_out = client.decoding["max_output_tokens"]
    assert e.upper_usd == pytest.approx(cost_usd("simulado", e.input_tokens, max_out * 2, PRICES))
    assert e.upper_usd >= e.usd
    assert client.calls == 0  # la estimación no genera


@pytest.mark.parametrize("name", ["A0", "B1-min", "B2-min", "C-min"])
def test_estimate_works_for_s2_configs_with_declared_approximation(sparc_root, name):
    """T028: las cuatro configuraciones de S2 usan el SQL previo; la estimación lo aproxima con las referencias y lo
    declara, sin generar."""
    from functools import partial

    from schema_agent.configs.base import get_config
    from schema_agent.data.schema import get_schema

    d = Dialogue(
        "train",
        0,
        "concert_singer",
        ["How many singers?", "And their names?", "Which of them are older than 30?"],
        ["SELECT count(*) FROM singer", "SELECT name FROM singer", "SELECT name FROM singer WHERE age > 30"],
    )
    client = FakeClient(model="simulado", prices=PRICES)
    kwargs = {} if name == "A0" else {"schema_of": partial(get_schema, root=sparc_root)}
    config = get_config(name, client=client, **kwargs)
    e = estimate(config, client, [d], sparc_root)
    assert e.turns == 3
    assert e.approximated_history is True
    assert e.input_tokens > 0 and e.upper_usd >= e.usd > 0
    assert client.calls == 0
