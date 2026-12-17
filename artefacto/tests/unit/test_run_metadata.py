"""`run.json` y `resumen.json` documentan la ejecución (T058: FR-011, FR-012, SC-003; constitución, principio III)."""

import json

import pytest

from schema_agent.configs.p import ConfigP
from schema_agent.models import SPARC_CONTAMINATION, TURN_GROUPS

from ._cli_run import RUN_ID, cli_run


@pytest.fixture(scope="module")
def produced(tmp_path_factory, sparc_root):
    runs, res, _ = cli_run(tmp_path_factory.mktemp("meta"), "clave-ficticia")
    run = json.loads((runs / RUN_ID / "run.json").read_text())
    summary = json.loads((res / RUN_ID / "resumen.json").read_text())
    turns = [json.loads(x) for x in (runs / RUN_ID / "turns.jsonl").read_text().splitlines()]
    return run, summary, turns


def test_run_json(produced):
    run, _, _ = produced
    assert run["state"] == "completed"
    assert run["model"] == "simulado" and run["model_version"]
    assert run["started_at"] and run["updated_at"]
    assert run["decoding"]["temperature"] == 0
    assert run["sample"]["seed"] == 2026 and run["sample"]["split"] == "train"
    assert len(run["sample"]["sha256"]) == 64
    assert run["prompt_sha256"] == ConfigP(client=None).prompt_sha256
    assert run["eval_code"] == {"repo": "test-suite-sql-eval", "commit": "e97acc5"}
    assert 0 < run["spent_usd"] <= run["budget_usd"]
    assert run["estimated_cost_usd"] > 0 and run["estimated_cost_upper_usd"] >= run["estimated_cost_usd"]


def test_resumen_json(produced):
    run, summary, turns = produced
    assert summary["run"] == run
    assert summary["limitations"][0] == SPARC_CONTAMINATION
    assert set(summary["by_turn_group"]) == set(TURN_GROUPS)
    per_turn = summary["cost"]["per_turn"]
    assert len(per_turn) == len(turns) == 66
    assert all(t["usd"] > 0 for t in per_turn)
    assert sum(t["usd"] for t in per_turn) == pytest.approx(summary["cost"]["usd"])
    assert summary["cost"]["usd"] == pytest.approx(run["spent_usd"])


def test_coste_por_turno_en_el_registro(produced):
    _, _, turns = produced
    for t in turns:
        call = t["output"]["llm_calls"][0]
        assert call["cost_usd"] > 0 and call["input_tokens"] > 0 and call["model_version"]
