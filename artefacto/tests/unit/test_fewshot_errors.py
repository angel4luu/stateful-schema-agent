"""R8 rules copied from R21 analysis."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from schema_agent.fewshot.errors import selection_error, value_error
from schema_agent.paths import RUNS
from schema_agent.runlog.store import RunStore

from ._records import record

ROOT = Path(__file__).resolve().parents[2]
R21 = "20261206-173146_A-min-estado-col_train_s2026"


def case(turn, sql, gold, ex=0):
    r = record(1, turn, ex, final_sql=sql)
    r.gold_sql = gold
    return r


def test_selection_principal_and_turn_filter():
    r = case(2, "SELECT a FROM t", "SELECT b FROM t")
    assert selection_error(r, False) and selection_error(r, True)
    assert not selection_error(replace(r, turn=1), False)
    assert not selection_error(replace(r, ex=1), False)
    assert not selection_error(case(2, "SELECT a FROM wrong", "SELECT b FROM t"), True)


def test_values_structure_and_double_quoted_literals():
    r = case(2, 'SELECT a FROM t WHERE name = "Ada"', "SELECT a FROM t WHERE name = 'Eve'")
    assert value_error(r)
    assert not value_error(replace(r, ex=1))
    assert not value_error(replace(r, turn=1))
    assert not value_error(replace(r, execution=replace(r.execution, ok=False)))
    assert not value_error(case(2, "SELECT a FROM t WHERE name = 'Ada'", "SELECT b FROM t WHERE name = 'Eve'"))


@pytest.mark.skipif(not (RUNS / R21).exists(), reason="R21 runs absent")
def test_r21_counts_match_versioned_design():
    expected = json.loads((ROOT / "resultados/exploracion/diseno/diseno.json").read_text())["cotas_ag_e2_r21"]["n"]
    records = list(RunStore(R21, RUNS).read_turns())
    assert sum(selection_error(r, True) for r in records) == expected["seleccion"]
    assert sum(value_error(r) for r in records) == expected["valores"]
