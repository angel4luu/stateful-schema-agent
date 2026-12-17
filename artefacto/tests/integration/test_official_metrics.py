"""Puerta SC-004 y equivalencia del adaptador con `evaluate()` oficial (T017, R1)."""

import pytest

from schema_agent.data.sample import draw_sample, sample_dialogues
from schema_agent.metrics.official import (
    OfficialMetrics,
    aggregate,
    official_evaluate,
    write_official_files,
)

TURN_KEYS = {"1": "turn 1", "2": "turn 2", "3": "turn 3", "4": "turn 4", ">4": "turn > 4"}


@pytest.fixture(scope="module")
def dialogues(sparc_root):
    return sample_dialogues(draw_sample("train", 20, 2026, sparc_root), sparc_root)


@pytest.fixture(scope="module")
def metrics(sparc_root):
    return OfficialMetrics(sparc_root)


def _score(metrics, dialogues, preds):
    turns, problems = [], []
    for d, pred in zip(dialogues, preds, strict=False):
        for i, (p, g) in enumerate(zip(pred, d.gold_sql, strict=False), start=1):
            s = metrics.score_turn(d.db_id, p, g)
            if s.gold_error:
                problems.append(f"{d.db_id} #{d.index} turno {i}: {s.gold_error} | {g}")
            turns.append(
                {"dialogue_index": d.index, "turn": i, "qm": s.qm, "ex": s.ex, "qm_parse_failed": s.qm_parse_failed}
            )
    return turns, problems


def test_gold_as_predictions_scores_100(metrics, dialogues):
    """(a) SC-004: las referencias como predicciones dan 100 % en QM, IM y EX."""
    turns, problems = _score(metrics, dialogues, [d.gold_sql for d in dialogues])
    assert not problems, "referencias que no se analizan o no se ejecutan:\n" + "\n".join(problems)
    failing = [t for t in turns if not (t["qm"] and t["ex"])]
    assert not failing, f"turnos de referencia que no puntúan 100 %: {failing}"
    agg = aggregate(turns)
    assert agg["qm"].pct == agg["im"].pct == agg["ex"].pct == 100.0
    assert agg["qm"].total == sum(d.n_turns for d in dialogues)
    assert agg["im"].total == 20


def _mixed_predictions(dialogues):
    """Predicciones variadas para que la comparación no sea trivial: referencia, la del turno anterior,
    una consulta fija, una vacía y una no analizable."""
    preds = []
    for k, d in enumerate(dialogues):
        p = []
        for i, g in enumerate(d.gold_sql):
            r = (k + i) % 4
            p.append(
                g
                if r == 0
                else d.gold_sql[i - 1]
                if r == 1 and i
                else "SELECT 1"
                if r == 2
                else ""
                if i == 0
                else "SELEC oops"
            )
        preds.append(p)
    return preds


@pytest.mark.parametrize("kind", ["gold", "mixed"])
def test_adapter_matches_official_evaluate(metrics, dialogues, sparc_root, tmp_path, kind):
    """(b) Los agregados del adaptador coinciden con los de `evaluate()` oficial sobre los mismos archivos."""
    preds = [d.gold_sql for d in dialogues] if kind == "gold" else _mixed_predictions(dialogues)
    turns, problems = _score(metrics, dialogues, preds)
    assert not problems
    agg = aggregate(turns)

    gold_f, pred_f = tmp_path / "gold.txt", tmp_path / "pred.txt"
    write_official_files([(d.db_id, d.gold_sql, p) for d, p in zip(dialogues, preds, strict=False)], gold_f, pred_f)
    off = official_evaluate(gold_f, pred_f, sparc_root)

    assert off["all"]["count"] == agg["qm"].total
    assert off["all"]["exact"] == pytest.approx(agg["qm"].correct / agg["qm"].total)
    assert off["all"]["exec"] == pytest.approx(agg["ex"].correct / agg["ex"].total)
    assert off["joint_all"]["count"] == agg["im"].total
    assert off["joint_all"]["exact"] == pytest.approx(agg["im"].correct / agg["im"].total)
    assert off["joint_all"]["exec"] == pytest.approx(agg["im_ex"].correct / agg["im_ex"].total)
    for g, key in TURN_KEYS.items():
        mine = agg["by_turn_group"][g]
        assert off[key]["count"] == mine["n_turns"]
        if mine["n_turns"]:
            assert off[key]["exact"] == pytest.approx(mine["qm"]["pct"] / 100)
            assert off[key]["exec"] == pytest.approx(mine["ex"]["pct"] / 100)
    if kind == "mixed":
        assert 0 < agg["qm"].correct < agg["qm"].total
        assert agg["qm_parse_failed"] > 0
