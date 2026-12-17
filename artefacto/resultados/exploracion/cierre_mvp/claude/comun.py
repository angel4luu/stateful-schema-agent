"""Shared helpers for the post hoc closing analyses of MVP-4 and MVP-5 (Claude Code's version).

Run the scripts from artefacto/. No model calls; only stored runs are read.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

from schema_agent.gate.stats import PairedBootstrap, Ratio
from schema_agent.models import TurnRecord

RUNS = Path("runs")
OUT = Path(__file__).resolve().parent
TUNING = {
    "ag": "20261202-175141_A-min_train_s2026",
    "base": "20261203-234615_A-min-estado-col_train_s2026",
    "r1": "20261209-002631_A-min-estado-col-r1_train_s2026",
    "r2": "20261208-234111_A-min-estado-col-r2_train_s2026",
    "r3": "20261209-015007_A-min-estado-col-r3_train_s2026",
    "ej1": "20261209-104114_A-min-estado-col-ej1_train_s2026",
    "ej2": "20261209-110803_A-min-estado-col-ej2_train_s2026",
    "ej3": "20261209-114205_A-min-estado-col-ej3_train_s2026",
}
GATE = {"g_ag": "20261204-141158_A-min_train_s2026", "g_e2": "20261206-173146_A-min-estado-col_train_s2026"}
MVP = {"mvp4": ("r1", "r2", "r3"), "mvp5": ("ej1", "ej2", "ej3")}
VARIANTS = MVP["mvp4"] + MVP["mvp5"]
Key = tuple[int, int]
Run = dict[Key, TurnRecord]


def load(run_id: str) -> Run:
    path = RUNS / run_id / "turns.jsonl"
    with path.open() as fh:
        recs = [TurnRecord.from_dict(json.loads(line)) for line in fh]
    return {(r.dialogue_index, r.turn): r for r in recs}


def load_tuning(repeats: Iterable[str] = ()) -> dict[str, Run]:
    runs = {name: load(rid) for name, rid in TUNING.items()}
    for i, rid in enumerate(repeats, 1):
        runs[f"rep{i}"] = load(rid)
    keys = set(runs["base"])
    assert len(keys) == 780, len(keys)
    for name, run in runs.items():
        assert set(run) == keys, f"{name}: turnos distintos de la línea base"
    return runs


def position(turn: int) -> str:
    return "≥4" if turn >= 4 else str(turn)


SCOPES = {"t2": lambda k: k[1] >= 2, "t1": lambda k: k[1] == 1, "todos": lambda k: True}


def delta(a: Mapping[Key, int], b: Mapping[Key, int], scope: str = "t2", boot: PairedBootstrap | None = None) -> dict:
    """ΔEX (b − a) in pp with the paired bootstrap by dialogue (10,000 resamples, seed 2026)."""
    keep = SCOPES[scope]
    per: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
    for k in a:
        if keep(k):
            per[k[0]][0] += a[k]
            per[k[0]][1] += b[k]
            per[k[0]][2] += 1
    pairs = [(Ratio(x[0], x[2]), Ratio(x[1], x[2])) for _, x in sorted(per.items())]
    iv = (boot or PairedBootstrap(10_000, 2026)).interval(pairs)
    n = sum(x[2] for x in per.values())
    return {
        "n": n,
        "ex_a_pct": round(100 * sum(x[0] for x in per.values()) / n, 2),
        "ex_b_pct": round(100 * sum(x[1] for x in per.values()) / n, 2),
        "delta_pp": round(iv.diff_pp, 2),
        "ci_low_pp": round(iv.low_pp, 2),
        "ci_high_pp": round(iv.high_pp, 2),
        "se_pp": round(iv.se_pp, 3),
    }


def ex_of(run: Run) -> dict[Key, int]:
    return {k: int(r.ex) for k, r in run.items()}


def dump(name: str, data: dict) -> None:
    (OUT / name).write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
