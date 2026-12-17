"""T023 (005, FR-008–FR-010): informe por nivel con tokens por turno, turnos con distracciones y decisión de FR-010.

Las métricas que ya calcula el informe 2 × 2 de 004 (EX, QM, IM, coste, correcciones, G1(b), procedencia) se inyectan
con un sustituto: aquí solo se prueba lo que añade el informe por nivel.
"""

from __future__ import annotations

import dataclasses

import pytest

from schema_agent.gate.report import RunData
from schema_agent.models import Run
from schema_agent.scale.report import ScaleError, ScaleEstimator

from ._records import record
from ._schemas import make_schema

CONFIGS = ("A0", "C-min", "A-min", "A-min-estado")
SCHEMA = make_schema(columns={"singer": ["id", "name"], "other_db__band": ["id", "name"]}, fks=())


def run(config: str, level: str = "n100", sha: str = "s") -> Run:
    return Run(
        run_id=f"{config}-{level}", config=config, config_version="1", prompt_sha256="", model="m", model_version="",
        decoding={}, sample={"path": "m.json", "sha256": "x"}, budget_usd=1, estimated_cost_usd=0,
        estimated_cost_upper_usd=0, spent_usd=0, started_at="", updated_at="", state="completed",
        data={"level": level, "root": "/r", "tables_sha256": sha},
    )  # fmt: skip


def records(config: str, distractor: bool = False):
    out = []
    for i in range(20):
        for t in (1, 2):
            sql = "SELECT name FROM other_db__band" if distractor and i < 4 and t == 2 else "SELECT name FROM singer"
            r = record(i, t, ex=1, final_sql=sql)
            tokens = 800 if config in ("A0", "A-min") else 200
            calls = [dataclasses.replace(c, input_tokens=tokens) for c in r.output.llm_calls]
            out.append(dataclasses.replace(r, output=dataclasses.replace(r.output, llm_calls=calls)))
    return tuple(out)


def stub_factorial(g1b_pct: float = 98.0):
    def f(_runs):
        return {
            "metrics": {c: {"ex_t2_pct": 90.0} for c in CONFIGS},
            "effects": {}, "corrections": {}, "after_previous": {},
            "g1b": {"pct": g1b_pct}, "provenance": {"pct": 100.0},
        }  # fmt: skip

    return f


def data(level="n100", sha="s", distractor_in=()):
    return [RunData(run(c, level, sha), records(c, c in distractor_in)) for c in CONFIGS]


def estimator(g1b=98.0, resamples=200):
    return ScaleEstimator(stub_factorial(g1b), lambda db: SCHEMA, resamples=resamples)


def test_tokens_ratio_and_distractor_turns():
    d = estimator().estimate("n100", data(distractor_in=("A-min",))).to_dict()
    assert d["level"] == "n100"
    assert d["metrics"]["A-min"]["input_tokens_per_turn"] == 800.0
    assert d["metrics"]["A-min-estado"]["input_tokens_per_turn"] == 200.0
    assert d["metrics"]["A-min"]["distractor_turns"] == 4 and d["metrics"]["A0"]["distractor_turns"] == 0
    assert d["metrics"]["A-min"]["ex_t2_pct"] == 90.0  # del informe 2 × 2
    assert d["token_ratio"]["ratio"] == pytest.approx(0.25)
    assert d["token_ratio"]["reduction_pct"] == pytest.approx(75.0)
    assert d["fr010"] == {"threshold_pct": 95.0, "g1b_pct": 98.0, "iterate": False}


def test_fr010_when_recall_drops():
    assert estimator(g1b=93.5).estimate("n100", data()).to_dict()["fr010"]["iterate"] is True


@pytest.mark.parametrize(
    ("level", "runs_kw"),
    [("n50", {}), ("n100", {"sha": "otra"})],
)
def test_runs_of_other_level_or_root_are_rejected(level, runs_kw):
    runs = data()
    runs[2] = RunData(run("A-min", **({"level": "n100", "sha": "otra"} if runs_kw else {})), runs[2].records)
    with pytest.raises(ScaleError):
        estimator().estimate(level, runs)
