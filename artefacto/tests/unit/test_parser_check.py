"""`arnes parser-check --split train` (T009; FR-007, SC-002, contracts/cli.md)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schema_agent import cli
from schema_agent.gate.parser_check import THRESHOLD_PCT, ParserCheck
from schema_agent.models import Dialogue

from ._schemas import make_schema


def dialogue(index: int, sqls: list[str]) -> Dialogue:
    return Dialogue(split="train", index=index, db_id="concert_toy", questions=["q"] * len(sqls), gold_sql=sqls)


def check(dialogues: list[Dialogue]) -> ParserCheck:
    return ParserCheck.run(dialogues, lambda _db: make_schema(), source_sha256="abc")


def test_counts_and_failures() -> None:
    r = check([dialogue(0, ["SELECT name FROM singer", "SELEC x"]), dialogue(1, ["SELECT capacity FROM stadium"])])
    assert (r.total, r.parsed) == (3, 2)
    assert r.pct == pytest.approx(200 / 3)
    assert r.passed is False
    assert len(r.failures) == 1
    f = r.failures[0]
    assert (f.db_id, f.dialogue_index, f.turn, f.sql) == ("concert_toy", 0, 2, "SELEC x")
    assert f.error


def test_threshold_is_99_and_inclusive() -> None:
    assert THRESHOLD_PCT == 99.0
    ok = ["SELECT name FROM singer"] * 99
    assert check([dialogue(0, [*ok, "SELEC x"])]).passed is True
    assert check([dialogue(0, [*ok[:98], "SELEC x", "SELEC y"])]).passed is False


def test_report_is_deterministic_json() -> None:
    ds = [dialogue(0, ["SELECT name FROM singer", "SELEC x"])]
    a, b = check(ds).to_dict(), check(ds).to_dict()
    assert json.dumps(a) == json.dumps(b)
    assert set(a) == {
        "split",
        "source_sha256",
        "sqlglot_version",
        "threshold_pct",
        "total",
        "parsed",
        "pct",
        "passed",
        "failures",
    }
    assert a["split"] == "train"


def test_cli_rejects_dev() -> None:
    with pytest.raises(SystemExit):
        cli.main(["parser-check", "--split", "dev"])


def test_cli_on_train(sparc_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "analizador_train.json"
    code = cli.main(["parser-check", "--split", "train", "--out", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))
    assert code == (0 if report["passed"] else 1)
    assert report["total"] == 9025
    assert report["parsed"] + len(report["failures"]) == report["total"]
    assert "analizadas" in capsys.readouterr().out
