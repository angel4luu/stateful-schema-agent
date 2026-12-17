"""Gasto de los turnos incompletos (004, T003): con dos llamadas por turno, una parada en la segunda no debe perder
el coste de la primera en `run.json` (principio III; FR-018)."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from schema_agent.configs.p import ConfigP, extract_sql
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.data.schema import get_schema
from schema_agent.harness.runner import RunStopped, new_run, run_dialogues
from schema_agent.harness.turn_input import build_turn_input
from schema_agent.llm.client import RawResponse, TransientError
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import ConfigOutput, TurnInput
from schema_agent.runlog.store import RunStore


class TwoCalls(ConfigP):
    """Configuración de prueba: dos llamadas por turno; la segunda, con un *prompt* el doble de largo."""

    name = "dos-llamadas"

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        prompt = self.build_prompt(turn_input)
        _, first = self.client.generate(prompt)
        text, second = self.client.generate(prompt + "\n" + prompt)
        return ConfigOutput(sql=extract_sql(text), raw_response=text, llm_calls=[first, second])


@dataclass
class FailsSecond(FakeClient):
    """Falla siempre (de forma transitoria) en la segunda llamada de cada turno, que agota los reintentos."""

    def _call(self, prompt: str) -> RawResponse:
        if self.calls % 2 == 1:
            raise TransientError("429 simulado")
        return super()._call(prompt)


@pytest.fixture(scope="module")
def dialogue(sparc_root):
    return sample_dialogues(draw_sample("train", 5, 2026, sparc_root), sparc_root)[0]


def first_call_budget(config, client, d, sparc_root) -> float:
    """Cabe la primera llamada del turno 1, pero no la segunda (su *prompt* es el doble de largo)."""
    ti = build_turn_input(d.questions, [], 1, get_schema(d.db_id, sparc_root).ddl, d.db_id)
    return client.max_call_cost_usd(client.count_tokens(config.build_prompt(ti))) * 1.001


def test_budget_stop_in_second_call_records_first_call_cost(tmp_path, dialogue, sparc_root):
    store = RunStore("b", tmp_path / "runs", tmp_path / "res")
    client = FakeClient.with_gold([dialogue])
    config = TwoCalls(client=client)
    metrics = OfficialMetrics(sparc_root)
    run = new_run(
        "b", config, client, {"path": "m", "sha256": "x"}, first_call_budget(config, client, dialogue, sparc_root)
    )
    store.write_run(run)

    with pytest.raises(RunStopped) as e:
        run_dialogues(config, [dialogue], store, run, metrics, sparc_root)
    assert e.value.state == "stopped_budget"
    saved = store.read_run()
    assert store.read_turns() == []
    assert client.calls == 1
    assert saved.spent_usd == pytest.approx(client.spent_usd)
    assert saved.spent_usd > 0
    assert saved.partial_turn_usd == pytest.approx(saved.spent_usd)

    # Al reanudar, el turno incompleto se repite entero; el total gastado es la suma real de llamadas.
    saved.budget_usd = 1.0
    run_dialogues(config, [dialogue], store, saved, metrics, sparc_root)
    recs = store.read_turns()
    assert len(recs) == dialogue.n_turns
    final = store.read_run()
    recorded = sum(c.cost_usd for r in recs for c in r.output.llm_calls)
    assert final.spent_usd == pytest.approx(recorded + final.partial_turn_usd)
    assert final.spent_usd == pytest.approx(client.spent_usd)


def test_retries_exhausted_in_second_call_records_first_call_cost(tmp_path, dialogue, sparc_root):
    store = RunStore("e", tmp_path / "runs", tmp_path / "res")
    client = FailsSecond(model="simulado", sleep=lambda _s: None)
    config = TwoCalls(client=client)
    run = new_run("e", config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    store.write_run(run)

    with pytest.raises(RunStopped) as e:
        run_dialogues(config, [dialogue], store, run, OfficialMetrics(sparc_root), sparc_root)
    assert e.value.state == "stopped_error"
    saved = store.read_run()
    assert store.read_turns() == []
    assert saved.spent_usd == pytest.approx(client.spent_usd)
    assert saved.spent_usd > 0
    assert saved.partial_turn_usd == pytest.approx(saved.spent_usd)
