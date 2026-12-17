"""Reintentos ante fallos transitorios (T031, R5)."""

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.harness.runner import RunStopped, new_run, run_dialogues
from schema_agent.llm.client import RETRY_WAITS_S
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.runlog.store import RunStore


@pytest.fixture(scope="module")
def dialogue(sparc_root):
    return sample_dialogues(draw_sample("train", 1, 2026, sparc_root), sparc_root)[0]


def test_transient_failures_are_retried_and_recorded():
    waits = []
    c = FakeClient(model="simulado", fail_times=3, sleep=waits.append)
    _, call = c.generate("hola")
    assert [r.wait_s for r in call.retries] == list(RETRY_WAITS_S[:3]) == waits
    assert all(r.error for r in call.retries)


def test_exhausted_retries_stop_run_with_error_and_it_resumes(tmp_path, dialogue, sparc_root):
    store = RunStore("e", tmp_path / "runs", tmp_path / "res")
    client = FakeClient.with_gold([dialogue], fail_times=6, sleep=lambda s: None)
    config = ConfigP(client=client)
    metrics = OfficialMetrics(sparc_root)
    run = new_run("e", config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    with pytest.raises(RunStopped) as e:
        run_dialogues(config, [dialogue], store, run, metrics, sparc_root)
    assert e.value.state == "stopped_error"
    assert store.read_run().state == "stopped_error"
    assert store.read_turns() == []

    client.fail_times = 0
    run_dialogues(config, [dialogue], store, store.read_run(), metrics, sparc_root)
    assert store.read_run().state == "completed"
    assert len(store.read_turns()) == dialogue.n_turns


def test_estimate_retries_transient_count_failures(dialogue, sparc_root):
    """T049: un 503 durante el conteo previo detuvo una ejecución antes de empezar; el conteo también se reintenta."""
    import threading

    from schema_agent.harness.estimate import estimate
    from schema_agent.llm.client import TransientError

    left = [2]
    guard = threading.Lock()

    class FlakyCount(FakeClient):
        def count_tokens(self, prompt):
            with guard:
                if left[0]:
                    left[0] -= 1
                    raise TransientError("503: The service is currently unavailable.")
            return super().count_tokens(prompt)

    waits = []
    client = FlakyCount(model="simulado", sleep=waits.append)
    est = estimate(ConfigP(client=client), client, [dialogue], sparc_root)
    assert est.turns == dialogue.n_turns
    assert len(waits) == 2 and set(waits) <= set(RETRY_WAITS_S[:2])  # el orden depende de los hilos
