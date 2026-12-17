"""Estimación con la corrección (004, T016; R7, FR-010, SC-005)."""

from __future__ import annotations

import pytest

from schema_agent.agentic.corrector import CORRECTION_ALLOWANCE_TOKENS
from schema_agent.configs.base import get_config
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.data.schema import get_schema
from schema_agent.harness.estimate import OUTPUT_MARGIN, estimate
from schema_agent.harness.turn_input import build_turn_input
from schema_agent.llm.client import cost_usd
from schema_agent.llm.fake import FakeClient


@pytest.fixture(scope="module")
def dialogues(sparc_root):
    return sample_dialogues(draw_sample("train", 2, 2026, sparc_root), sparc_root)


def test_single_call_estimate_unchanged(dialogues, sparc_root):
    client = FakeClient(model="simulado")
    e = estimate(get_config("A0", client=client), client, dialogues, sparc_root)
    assert e.with_correction_usd is None
    assert e.upper_usd == cost_usd(client.model, e.input_tokens, e.max_output_tokens * e.turns, client.prices)


def test_agentic_estimate_reports_three_figures(dialogues, sparc_root):
    client = FakeClient(model="simulado")
    a0 = estimate(get_config("A0", client=client), client, dialogues, sparc_root)
    config = get_config("A-min", client=client)
    e = estimate(config, client, dialogues, sparc_root)

    # Sin correcciones: lo mismo que A0, cuyo prompt de generación usa A-min.
    assert (e.turns, e.input_tokens, e.output_tokens, e.usd) == (a0.turns, a0.input_tokens, a0.output_tokens, a0.usd)

    correction_in = 0
    for d in dialogues:
        ddl = get_schema(d.db_id, sparc_root).ddl
        for t in range(1, d.n_turns + 1):
            ti = build_turn_input(d.questions, d.gold_sql[: t - 1], t, ddl, d.db_id)
            correction_in += client.count_tokens(config.correction_prompt_bound(ti)) + CORRECTION_ALLOWANCE_TOKENS
    assert e.correction_input_tokens == correction_in
    # Una corrección en cada turno, con la misma salida estimada que la generación.
    assert e.with_correction_usd == pytest.approx(
        cost_usd(client.model, e.input_tokens + correction_in, 2 * e.output_tokens, client.prices)
    )
    # Cota superior: dos llamadas por turno, cada una con el máximo de salida.
    assert e.upper_usd == pytest.approx(
        cost_usd(client.model, e.input_tokens + correction_in, 2 * e.max_output_tokens * e.turns, client.prices)
    )
    assert e.usd < e.with_correction_usd < e.upper_usd
    assert OUTPUT_MARGIN == 1.5
