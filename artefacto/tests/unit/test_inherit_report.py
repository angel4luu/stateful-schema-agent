"""Synthetic tuning-report and power contracts (T022–T023)."""

from dataclasses import replace

import pytest

from schema_agent.gate.report import RunData
from schema_agent.inherit.report import InheritPower, TuningReport
from schema_agent.models import Run

from ._records import record


def run(
    config: str, records: list, *, model: str = "simulado", sample: str = "sample", root: str = "tables"
) -> RunData:
    metadata = Run(
        run_id=f"run-{config}",
        config=config,
        config_version="1",
        prompt_sha256="p",
        model=model,
        model_version="s",
        decoding={},
        sample={"path": "sample.json", "sha256": sample},
        budget_usd=1,
        estimated_cost_usd=0,
        estimated_cost_upper_usd=0,
        spent_usd=0,
        started_at="",
        updated_at="",
        state="completed",
        data={"level": "n100", "tables_sha256": root},
    )
    return RunData(metadata, tuple(records))


def pairs() -> list[tuple[RunData, RunData]]:
    baseline = [record(i, t, int(i == 1), final_sql="SELECT x FROM t") for i in range(1, 5) for t in (1, 2)]
    for r in baseline:
        r.gold_sql = "SELECT x FROM t"
    modified = [replace(r, ex=int(r.dialogue_index <= 3)) for r in baseline]
    for r in modified:
        r.output.details["inherit"] = {"applied": r.turn == 2, "skip_reason": None if r.turn == 2 else "first_turn"}
    return [(run("A-min-estado-col", baseline), run("A-min-estado-col-r1", modified))]


@pytest.mark.parametrize("change", ["sample", "model", "root", "config", "turn"])
def test_rejects_unpaired_runs(change: str) -> None:
    base, module = pairs()[0]
    if change == "turn":
        module = replace(module, records=module.records[:-1])
    elif change == "config":
        module = replace(module, run=replace(module.run, config="A-min-r1"))
    elif change == "sample":
        module = replace(module, run=replace(module.run, sample={"path": "other", "sha256": "other"}))
    elif change == "model":
        module = replace(module, run=replace(module.run, model="other"))
    else:
        module = replace(module, run=replace(module.run, data={"level": "n100", "tables_sha256": "other"}))
    with pytest.raises(ValueError):
        TuningReport().build([(base, module)])


def test_report_measures_pair_and_reproducibility() -> None:
    data = pairs()
    report = TuningReport().build(data)
    assert report == TuningReport().build(data)
    module = report["metrics"]["A-min-estado-col-r1"]
    assert module["ex_t2_pct"] == 75
    assert module["ex_by_turn"]["2"] == {"n": 4, "pct": 75}
    assert module["ex_by_turn"]["≥5"] == {"n": 0, "pct": 0}
    assert module["application_rate_pct"] == 100
    assert module["failure_rate_pct"] == 0
    assert module["input_tokens_per_turn"] == 10
    assert module["output_tokens_per_turn"] == 5
    assert module["calls_per_turn"] == 1
    assert module["cost_per_turn_usd"] == 0.001
    assert report["pairs"]["A-min-estado-col:r1"]["delta_ex"]["diff_pp"] == 50
    assert report["pairs"]["A-min-estado-col:r1"]["delta_ex"]["n_dialogues"] == 4
    assert report["selected_variant"]["config"] == "A-min-estado-col-r1"
    assert "Ajuste" in TuningReport.markdown(report)


def test_variant_tie_uses_fewer_input_tokens() -> None:
    data = pairs()
    base, first = data[0]
    second = replace(first, run=replace(first.run, config="A-min-estado-col-r2", run_id="run-r2"))
    second_records = [
        replace(r, output=replace(r.output, llm_calls=[replace(c, input_tokens=5) for c in r.output.llm_calls]))
        for r in second.records
    ]
    second = replace(second, records=tuple(second_records))
    report = TuningReport().build([data[0], (base, second)])
    assert report["selected_variant"]["variant"] == "V2"


def test_heritage_union_counts_one_turn_once_and_module_failure() -> None:
    previous = record(1, 1, 1, final_sql="SELECT x FROM old_table WHERE x = 1")
    previous.gold_sql = "SELECT x FROM old_table WHERE x = 1"
    current = record(
        1,
        2,
        0,
        final_sql="SELECT x FROM old_table",
        details={"inherit": {"applied": False, "skip_reason": "invalid_decision"}},
    )
    current.input["previous_predicted_sql"] = [previous.output.sql]
    current.gold_sql = "SELECT x FROM new_table WHERE x = 1"
    baseline = run("A-min-estado-col", [previous, current])
    module = run("A-min-estado-col-r1", [previous, current])
    values = TuningReport().build([(baseline, module)])["metrics"]["A-min-estado-col-r1"]
    assert values["heritage_counts"] == {"over": 1, "under": 1, "union": 1, "turns_t2": 1}
    assert values["failure_rate_pct"] == 100
    assert values["application_rate_pct"] == 0


def test_ag_e2_module_token_ratio() -> None:
    e2_base, e2_module = pairs()[0]
    ag_base = replace(e2_base, run=replace(e2_base.run, config="A-min", run_id="ag-base"))
    ag_module = replace(e2_module, run=replace(e2_module.run, config="A-min-r1", run_id="ag-r1"))
    ag_records = [
        replace(r, output=replace(r.output, llm_calls=[replace(c, input_tokens=20) for c in r.output.llm_calls]))
        for r in ag_module.records
    ]
    ag_module = replace(ag_module, records=tuple(ag_records))
    result = TuningReport().build([(e2_base, e2_module), (ag_base, ag_module)])
    assert result["token_ratio_ag_e2_over_ag"]["r1"] == 0.5


def test_power_uses_two_pp_target_and_author_decision() -> None:
    base, module = pairs()[0]
    power = InheritPower().build(base, module, capacity=1018)
    assert power["target_pp"] == 2.0
    assert power["factor"] == 2.80
    assert power["table"][0]["n"] == 200
    assert power["table"][-1]["n"] == 1018
    assert power["recommended_n"] == 1018 or power["table"][power["recommended_n"] - 200]["mdd_pp"] <= 2.0
    negative = replace(module, records=base.records)
    assert InheritPower().build(base, negative, capacity=1018)["recomendacion"] == "decision_autora"


def test_review_public_data_and_v2_failures() -> None:
    """Revisión de US2: el informe no lleva la ruta local, y una decisión inválida de V2 cuenta como fallo."""
    from schema_agent.inherit.report import _metrics, public_data

    assert public_data({"level": "n100", "root": "/home/x/n100", "tables_sha256": "abc"}) == {
        "level": "n100",
        "tables_sha256": "abc",
    }
    from unit._records import record

    bad_v2 = {"applied": True, "skip_reason": None, "decision": {"valid": False}}
    unparseable = {"applied": False, "skip_reason": "unparseable", "decision": None}
    recs = [
        record(0, 1, ex=1),
        record(0, 2, ex=1, details={"inherit": bad_v2}),
        record(0, 3, ex=1, details={"inherit": unparseable}),
    ]
    m = _metrics(recs)
    assert m["failure_rate_pct"] == 50.0
    assert m["application_rate_pct"] == 50.0
