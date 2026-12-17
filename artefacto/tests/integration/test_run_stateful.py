"""A0, B1-min, B2-min y C-min de extremo a extremo con el modelo simulado; reanudación con estado idéntico
(T022; FR-021, R3, R9)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from schema_agent.configs.base import Configuration, get_config
from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.data.schema import DbSchema, get_schema
from schema_agent.harness.runner import new_run, resume_mismatches, run_dialogues
from schema_agent.llm.client import RawResponse
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import Dialogue, TurnRecord
from schema_agent.runlog.store import RunStore
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams

CONFIGS = ["A0", "B1-min", "B2-min", "C-min"]


@pytest.fixture(scope="module")
def dialogues(sparc_root: Path) -> list[Dialogue]:
    ds = sample_dialogues(draw_sample("train", 20, 2026, sparc_root), sparc_root)
    return [d for d in ds if d.n_turns >= 3][:3]


def answers(dialogues: list[Dialogue]) -> dict[str, str]:
    """Referencia en los turnos impares y una consulta de otra tabla en los pares: historial variado."""
    out = {}
    for d in dialogues:
        for i, (q, g) in enumerate(zip(d.questions, d.gold_sql, strict=True)):
            out[q] = g if i % 2 == 0 else d.gold_sql[0]
    return out


class InterruptingClient(FakeClient):
    """Simula una interrupción (Ctrl+C) en la llamada número `stop_at`, una sola vez."""

    stop_at: int = 0

    def _call(self, prompt: str) -> RawResponse:
        if self.stop_at and self.calls + 1 == self.stop_at:
            self.stop_at = 0
            raise KeyboardInterrupt
        return super()._call(prompt)


def build(name: str, client: FakeClient, sparc_root: Path, params_path: Path = DEFAULT_PARAMS_PATH) -> Configuration:
    def schema_of(db: str) -> DbSchema:
        return get_schema(db, sparc_root)

    kwargs = {} if name == "A0" else {"params": StateParams.load(params_path), "schema_of": schema_of}
    return get_config(name, client=client, **kwargs)


def run(
    name: str, tmp: Path, dialogues: list[Dialogue], sparc_root: Path, stop_at: int = 0
) -> tuple[list[TurnRecord], RunStore]:
    client = InterruptingClient(model="simulado", answers=answers(dialogues))
    client.stop_at = stop_at
    config = build(name, client, sparc_root)
    store = RunStore(name, tmp / "runs", tmp / "res")
    r = new_run(name, config, client, {"path": "m", "sha256": "x"}, budget_usd=1.0)
    metrics = OfficialMetrics(sparc_root)
    if stop_at:
        with pytest.raises(KeyboardInterrupt):
            run_dialogues(config, dialogues, store, r, metrics, sparc_root)
        r = store.read_run()
        assert r.state == "interrupted"
        assert 0 < store.count_turns() < sum(d.n_turns for d in dialogues)
        config = build(name, client, sparc_root)  # proceso nuevo: configuración recién creada
    run_dialogues(config, dialogues, store, r, metrics, sparc_root)
    return sorted(store.read_turns(), key=lambda x: (x.dialogue_index, x.turn)), store


@pytest.mark.parametrize("name", CONFIGS)
def test_end_to_end_with_simulated_model(
    tmp_path: Path, dialogues: list[Dialogue], sparc_root: Path, name: str
) -> None:
    recs, store = run(name, tmp_path, dialogues, sparc_root)
    assert len(recs) == sum(d.n_turns for d in dialogues)
    assert store.read_run().state == "completed"
    assert all(len(r.output.llm_calls) == 1 for r in recs)
    if name == "A0":
        assert all(r.output.details == {} for r in recs)
    else:
        assert all("state_block" in r.output.details for r in recs)
        assert all(r.output.details["state_block"] == "" for r in recs if r.turn == 1)
    if name == "C-min":
        assert all(r.output.details["restricted"]["full_schema"] for r in recs if r.turn == 1)
    run_json = store.read_run()
    params = StateParams.load(DEFAULT_PARAMS_PATH)
    assert run_json.params_sha256 == ("" if name == "A0" else params.sha256)


@pytest.mark.parametrize("name", ["B2-min", "C-min"])
def test_resume_mid_dialogue_gives_identical_details(
    tmp_path: Path, dialogues: list[Dialogue], sparc_root: Path, name: str
) -> None:
    """FR-021: interrumpir a mitad de un diálogo y reanudar da el mismo estado, traza y subesquema."""
    stop_at = dialogues[0].n_turns + 2  # dentro del segundo diálogo, tras su turno 1
    full, _ = run(name, tmp_path / "full", dialogues, sparc_root)
    resumed, _ = run(name, tmp_path / "resumed", dialogues, sparc_root, stop_at=stop_at)
    assert [(r.dialogue_index, r.turn, r.output.sql, r.output.details) for r in resumed] == [
        (r.dialogue_index, r.turn, r.output.sql, r.output.details) for r in full
    ]


def test_resume_rejects_other_params_or_template(tmp_path: Path, dialogues: list[Dialogue], sparc_root: Path) -> None:
    client = FakeClient(model="simulado")
    config = build("C-min", client, sparc_root)
    r = new_run("x", config, client, {"path": "m", "sha256": "s"}, budget_usd=1.0)
    assert resume_mismatches(r, config, client, "s") == []
    other = tmp_path / "estado.toml"
    other.write_text(
        DEFAULT_PARAMS_PATH.read_text(encoding="utf-8").replace("theta = 2", "theta = 3"), encoding="utf-8"
    )
    changed = build("C-min", client, sparc_root, other)
    assert any("parámetros" in m for m in resume_mismatches(r, changed, client, "s"))
    r2 = dataclasses.replace(r, prompt_sha256="0" * 64)
    assert any("prompt" in m for m in resume_mismatches(r2, config, client, "s"))
