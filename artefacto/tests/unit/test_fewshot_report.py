"""Synthetic 007 tuning and power contracts."""

from dataclasses import replace

import pytest

from schema_agent.fewshot.report import FewshotPower, FewshotTuningReport, validate_pair

from ._records import record
from .test_inherit_report import run


def pair(arm="A-min-estado-col", suffix="ej1", ex=(1, 0, 1, 1), tokens=10):
    base = [record(i, t, 0, final_sql="SELECT a FROM t") for i in range(1, 5) for t in (1, 2)]
    module = [replace(r, ex=ex[r.dialogue_index - 1] if r.turn == 2 else 1) for r in base]
    for r in base + module:
        r.gold_sql = "SELECT a FROM t"
    for r in module:
        r.output = replace(
            r.output,
            llm_calls=[replace(c, input_tokens=tokens, latency_s=0.2) for c in r.output.llm_calls],
            details={
                "fewshot": {
                    "variant": "V1",
                    "retrieval": {"short": True},
                    "value_fixes": [{"status": "replaced", "stage": "generation"}],
                    "latency_ms": 100,
                }
            },
        )
    return run(arm, base), run(f"{arm}-{suffix}", module)


@pytest.mark.parametrize("change", ["sample", "model", "root", "config", "turn", "state"])
def test_pair_validation(change):
    base, module = pair()
    if change == "turn":
        module = replace(module, records=module.records[:-1])
    elif change == "config":
        module = replace(module, run=replace(module.run, config="A-min-ej1"))
    elif change == "state":
        module = replace(module, run=replace(module.run, state="running"))
    elif change == "sample":
        module = replace(module, run=replace(module.run, sample={"path": "other", "sha256": "other"}))
    elif change == "model":
        module = replace(module, run=replace(module.run, model="other"))
    else:
        module = replace(module, run=replace(module.run, data={"level": "n100", "tables_sha256": "other"}))
    with pytest.raises(ValueError):
        validate_pair(base, module)


def test_report_measures_and_reproducibility():
    base, module = pair()
    result = FewshotTuningReport().build([(base, module)])
    assert result == FewshotTuningReport().build([(base, module)])
    m = result["metrics"][module.run.config]
    assert m["ex_t2_pct"] == 75
    assert m["qm_t2_pct"] == 0 and m["im_pct"] == 0
    assert m["ex_by_turn"]["1"] == {"n": 4, "pct": 100}
    assert m["ex_by_turn"]["2"] == {"n": 4, "pct": 75}
    assert m["ex_by_turn"]["≥5"] == {"n": 0, "pct": 0}
    assert m["input_tokens_per_turn"] == 10 and m["output_tokens_per_turn"] == 5
    assert m["calls_per_turn"] == 1 and m["latency_s_per_turn"] == 0.3
    assert m["cost_per_turn_usd"] == 0.001
    assert m["replaced_literals_by_stage"] == {"generation": 8}
    assert m["short_retrievals"] == 8
    assert result["pairs"]["A-min-estado-col:variant:V1"]["delta_ex"]["diff_pp"] == 75
    assert result["selected_variant"]["variant"] == "V1"
    assert result["values_decision"] == "sin_medir"
    assert "/home/" not in str(result)
    assert "variante" in FewshotTuningReport.markdown(result).lower()


def test_values_ratio_and_tie():
    base, v1 = pair(ex=(1, 1, 1, 1), tokens=20)
    _, v2 = pair(suffix="ej2", ex=(1, 1, 1, 1), tokens=10)
    ag, agv = pair(arm="A-min", tokens=20)
    values = replace(v2, run=replace(v2.run, config="A-min-estado-col-ej2v", run_id="values"))
    result = FewshotTuningReport().build([(base, v1), (base, v2), (v2, values), (ag, agv)])
    assert result["selected_variant"]["variant"] == "V2"
    assert result["values_decision"] == "entra"
    assert result["token_ratio_ag_e2_over_ag"]["ej1"] == 1.0


def test_power_rule_and_nonpositive_delta():
    base, module = pair()
    p = FewshotPower().build(base, module)
    assert p["target_pp"] == 2 and p["factor"] == 2.8
    assert p["table"][0]["n"] == 200 and p["table"][-1]["n"] == 1018
    assert p["recommended_n"] <= 1018
    assert FewshotPower().build(base, replace(module, records=base.records))["recomendacion"] == "decision_autora"


def test_error_percentages_and_negative_values_decision():
    base, variant = pair(ex=(0, 0, 0, 0))
    records = list(variant.records)
    selection = records[5]
    selection.output.sql = "SELECT b FROM t"
    selection.gold_sql = "SELECT a FROM t"
    value = records[3]
    value.output.sql = "SELECT a FROM t WHERE name = 'Ada'"
    value.gold_sql = "SELECT a FROM t WHERE name = 'Eve'"
    variant = replace(variant, records=tuple(records))
    values = replace(variant, run=replace(variant.run, config="A-min-estado-col-ej1v", run_id="values"))
    poorer = tuple(replace(r, ex=0) for r in values.records)
    improved = tuple(replace(r, ex=1 if r.turn == 2 and r.dialogue_index == 1 else r.ex) for r in variant.records)
    variant = replace(variant, records=improved)
    values = replace(values, records=poorer)
    result = FewshotTuningReport().build([(base, variant), (variant, values)])
    m = result["metrics"][variant.run.config]
    assert m["selection_error_pct"] == 25
    assert m["value_error_pct"] == 25
    assert result["values_decision"] == "no_entra"


def test_markdown_table_columns_match_header() -> None:
    """Reviewer fix (2026-12-09): the separator row had one column fewer than the header."""
    from schema_agent.fewshot.report import FewshotTuningReport

    metrics = {
        "ex_t2_pct": 0.0,
        "qm_t2_pct": 0.0,
        "im_pct": 0.0,
        "input_tokens_per_turn": 0.0,
        "output_tokens_per_turn": 0.0,
        "calls_per_turn": 0.0,
        "latency_s_per_turn": 0.0,
        "cost_per_turn_usd": 0.0,
        "selection_error_pct": 0.0,
        "value_error_pct": 0.0,
        "replaced_literals_by_stage": {},
        "short_retrievals": 0,
        "ex_by_turn": {},
    }
    report = {
        "sample": {"path": "s", "sha256": "x"},
        "model": "m",
        "data": {},
        "metrics": {"A-min": metrics},
        "pairs": {},
        "token_ratio_ag_e2_over_ag": {},
        "selected_variant": None,
        "values_decision": "sin_medir",
    }
    rows = [line for line in FewshotTuningReport.markdown(report).splitlines() if line.startswith("|")]
    assert len({row.count("|") for row in rows}) == 1
