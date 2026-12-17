"""R10: the original R21 and design heuristics, applied to turn records."""

import json
from pathlib import Path

import pytest

from schema_agent.inherit.heritage import overinherited, underinherited
from schema_agent.runlog.store import RunStore

from ._records import record

ARTEFACTO = Path(__file__).resolve().parents[2]
RUNS = ARTEFACTO / "runs"
A = "20261204-141158_A-min_train_s2026"
B = "20261206-173146_A-min-estado-col_train_s2026"


def test_overinherited_table_and_condition() -> None:
    table = record(1, 2, 0, final_sql="SELECT * FROM old_table")
    table.input["previous_predicted_sql"] = ["SELECT * FROM old_table"]
    table.gold_sql = "SELECT * FROM new_table"
    assert overinherited(table)

    condition = record(1, 2, 0, final_sql="SELECT x FROM t WHERE t1.x = 'old'")
    condition.input["previous_predicted_sql"] = ["SELECT x FROM t WHERE t1.x = 'old'"]
    condition.gold_sql = "SELECT x FROM t WHERE x = 'new'"
    assert overinherited(condition)
    condition.ex = 1
    assert not overinherited(condition)


def test_underinherited_and_first_turn() -> None:
    previous = record(1, 1, 1, final_sql="SELECT x FROM t WHERE x = 1")
    previous.gold_sql = "SELECT x FROM t WHERE x = 1"
    current = record(1, 2, 0, final_sql="SELECT x FROM t")
    current.gold_sql = "SELECT x FROM t WHERE x = 1"
    assert underinherited(current, previous)
    current.ex = 1
    assert not underinherited(current, previous)
    current.ex = 0
    current.turn = 1
    current.input["previous_predicted_sql"] = ["SELECT * FROM old_table"]
    assert not overinherited(current)
    assert not underinherited(current, previous)


@pytest.mark.skipif(
    not (RUNS / A / "run.json").exists() or not (RUNS / B / "run.json").exists(), reason="R21 runs absent"
)
def test_r21_counts_match_versioned_aggregates() -> None:
    a, b = (RunStore(run_id, RUNS).read_turns() for run_id in (A, B))
    over = json.loads((ARTEFACTO / "resultados/exploracion/r21/sobreherencia.json").read_text())
    design = json.loads((ARTEFACTO / "resultados/exploracion/diseno/diseno.json").read_text())
    for tag, recs in (("A", a), ("B", b)):
        assert sum(overinherited(r) for r in recs) == over["herencia_sobrante"][tag]["con_herencia"]
    previous = {(r.dialogue_index, r.turn): r for r in b}
    omitted = sum(underinherited(r, previous.get((r.dialogue_index, r.turn - 1))) for r in b)
    assert omitted == design["cotas_ag_e2_r21"]["n"]["herencia_omitida"]
