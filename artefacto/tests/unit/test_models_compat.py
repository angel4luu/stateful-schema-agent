"""Los registros de S1 se siguen cargando tras ampliar los modelos en S2 (T003; R9, data-model.md)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schema_agent.models import ConfigOutput, Run, TurnRecord
from schema_agent.paths import ARTEFACTO

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "s1_run"
LOCAL_S1_RUNS = sorted((ARTEFACTO / "runs").glob("20261130-*_P_train_s2026"))


def load_run(path: Path) -> Run:
    return Run.from_dict(json.loads((path / "run.json").read_text(encoding="utf-8")))


def load_turns(path: Path) -> list[TurnRecord]:
    lines = (path / "turns.jsonl").read_text(encoding="utf-8").splitlines()
    return [TurnRecord.from_dict(json.loads(line)) for line in lines if line.strip()]


def test_s1_run_json_loads_with_empty_new_fields() -> None:
    run = load_run(FIXTURE)
    assert run.config == "P"
    assert run.params_sha256 == ""
    assert run.prereg == {}


def test_s1_turns_load_with_empty_details() -> None:
    turns = load_turns(FIXTURE)
    assert len(turns) == 3
    assert all(t.output.details == {} for t in turns)
    assert turns[0].output.sql == "SELECT Name FROM storm"


def test_s1_records_round_trip_unchanged_except_new_keys() -> None:
    raw = json.loads((FIXTURE / "turns.jsonl").read_text(encoding="utf-8").splitlines()[0])
    again = TurnRecord.from_dict(raw).to_dict()
    assert again["output"].pop("details") == {}
    for call in again["output"]["llm_calls"]:
        assert call.pop("finish_reason") == ""  # campo de S1 posterior a esta ejecución (T063 de 002)
    assert again == raw
    run_raw = json.loads((FIXTURE / "run.json").read_text(encoding="utf-8"))
    run_again = load_run(FIXTURE).to_dict()
    assert run_again.pop("params_sha256") == ""
    assert run_again.pop("prereg") == {}
    assert run_again.pop("partial_turn_usd") == 0.0  # 004/FR-018
    assert run_again.pop("deps") == {}  # 004/R12
    assert run_again.pop("data") == {}  # 005/R2: raíz de datos (vacía = copia de SParC)
    assert run_again == run_raw


def test_new_fields_round_trip() -> None:
    out = ConfigOutput(sql="SELECT 1", raw_response="SELECT 1", details={"prev_parse_status": "ok", "state_block": ""})
    assert ConfigOutput.from_dict(json.loads(out.to_json())) == out
    run = load_run(FIXTURE)
    run.params_sha256 = "a" * 64
    run.prereg = {"path": "specs/003-mvp-estado/preregistro.md", "sha256": "b" * 64, "commit": "abc1234"}
    assert Run.from_dict(json.loads(run.to_json())) == run


def test_default_details_are_not_shared() -> None:
    a = ConfigOutput(sql="", raw_response="")
    b = ConfigOutput(sql="", raw_response="")
    a.details["x"] = 1
    assert b.details == {}


@pytest.mark.parametrize("run_dir", LOCAL_S1_RUNS, ids=lambda p: p.name)
def test_every_local_s1_run_loads(run_dir: Path) -> None:
    """Todos los registros locales de S1 (runs/ no se versiona: se omite si no están)."""
    load_run(run_dir)
    if (run_dir / "turns.jsonl").is_file():
        assert all(t.output.details == {} for t in load_turns(run_dir))
