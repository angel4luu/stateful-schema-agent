"""TuningCriterion y registro de iteraciones (T023; FR-013, R15)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from schema_agent.gate.tuning import (
    MIN_TABLE_RECALL_PCT,
    GitAnnotationChecker,
    IterationLog,
    Stage,
    TuningCriterion,
    TuningError,
    TuningIteration,
    ex_after_first_turn,
)


@dataclass(frozen=True)
class Rec:
    turn: int
    ex: int


def recs(ex_by_turn: list[int]) -> list[Rec]:
    return [Rec(t, ex) for t, ex in enumerate(ex_by_turn, start=1)]


class TestCriterion:
    def test_ex_only_from_turn_two(self) -> None:
        assert ex_after_first_turn(recs([0, 1, 1, 0]) + recs([1, 1])) == pytest.approx(75.0)

    def test_b_kept_only_if_strictly_better(self) -> None:
        c = TuningCriterion()
        better = c.for_b(recs([0, 1, 1]), reference=50.0)
        assert (better.value, better.valid, better.kept) == (100.0, True, True)
        tie = c.for_b(recs([0, 1, 0]), reference=50.0)
        assert tie.kept is False  # empate → no se conserva

    def test_baseline_has_no_decision(self) -> None:
        v = TuningCriterion().for_b(recs([1, 1]), reference=None)
        assert v.kept is False and v.reference is None

    def test_c_invalid_below_table_recall(self) -> None:
        assert MIN_TABLE_RECALL_PCT == 95.0
        c = TuningCriterion()
        ok = c.for_c(recs([0, 1, 1]), reference=50.0, table_recall_pct=95.0)
        assert ok.valid and ok.kept
        low = c.for_c(recs([0, 1, 1]), reference=50.0, table_recall_pct=94.9)
        assert not low.valid and not low.kept
        assert low.to_dict()["table_recall_pct"] == 94.9


class FakeChecker:
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok

    def annotated_before(self, commit: str, marker: str, when: str) -> bool:
        return self.ok


def it(iid: str, stage: Stage, kept: bool = False) -> TuningIteration:
    return TuningIteration(
        id=iid,
        stage=stage,
        annotation_commit="abc1234",
        run_ids=(f"run-{iid}",),
        value=50.0,
        reference=40.0,
        valid=True,
        kept=kept,
    )


class TestLog:
    WHEN = "2026-12-02T10:00:00-05:00"

    def test_limits_three_b_two_c(self, tmp_path: Path) -> None:
        log = IterationLog(tmp_path / "ajuste" / "iteraciones.json", FakeChecker())
        log.add(it("0", Stage.BASELINE), self.WHEN)
        for i in (1, 2, 3):
            log.add(it(f"B{i}", Stage.B), self.WHEN)
        with pytest.raises(TuningError, match="B"):
            log.add(it("B4", Stage.B), self.WHEN)
        log.add(it("C0", Stage.BASELINE), self.WHEN)
        log.add(it("C1", Stage.C), self.WHEN)
        log.add(it("C2", Stage.C), self.WHEN)
        with pytest.raises(TuningError, match="C"):
            log.add(it("C3", Stage.C), self.WHEN)

    def test_persisted_and_reloaded(self, tmp_path: Path) -> None:
        path = tmp_path / "iteraciones.json"
        IterationLog(path, FakeChecker()).add(it("B1", Stage.B, kept=True), self.WHEN)
        again = IterationLog(path, FakeChecker())
        assert again.entries() == (it("B1", Stage.B, kept=True),)
        assert json.loads(path.read_text(encoding="utf-8"))["iterations"][0]["stage"] == "B"

    def test_duplicate_id_rejected(self, tmp_path: Path) -> None:
        log = IterationLog(tmp_path / "i.json", FakeChecker())
        log.add(it("B1", Stage.B), self.WHEN)
        with pytest.raises(TuningError, match="B1"):
            log.add(it("B1", Stage.B), self.WHEN)

    def test_unversioned_annotation_rejected(self, tmp_path: Path) -> None:
        log = IterationLog(tmp_path / "i.json", FakeChecker(ok=False))
        with pytest.raises(TuningError, match="anotación"):
            log.add(it("B1", Stage.B), self.WHEN)
        log.add(it("0", Stage.BASELINE), self.WHEN)  # las líneas base no exigen anotación previa
        assert not (tmp_path / "i.json").read_text(encoding="utf-8").count('"B1"')


def git(repo: Path, *args: str) -> str:
    cmd = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.org", *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


class TestGitChecker:
    @pytest.fixture
    def repo(self, tmp_path: Path) -> Path:
        git(tmp_path, "init", "-q")
        (tmp_path / "specs").mkdir()
        (tmp_path / "specs" / "research.md").write_text("# R\n\n### Iteración B1\n\ncambio\n", encoding="utf-8")
        git(tmp_path, "add", ".")
        git(tmp_path, "commit", "-q", "-m", "anotación B1")
        return tmp_path

    def test_annotation_committed_before_run(self, repo: Path) -> None:
        checker = GitAnnotationChecker(repo, "specs/research.md")
        commit = git(repo, "rev-parse", "HEAD")
        date = git(repo, "log", "-1", "--format=%cI")
        assert checker.annotated_before(commit, "B1", "2999-01-01T00:00:00+00:00") is True
        assert checker.annotated_before(commit, "B1", "2000-01-01T00:00:00+00:00") is False  # ejecución anterior
        assert checker.annotated_before(commit, "B2", "2999-01-01T00:00:00+00:00") is False  # sin anotación
        assert checker.annotated_before("0" * 40, "B1", "2999-01-01T00:00:00+00:00") is False  # commit inexistente
        assert date

    def test_uncommitted_annotation_does_not_count(self, repo: Path) -> None:
        (repo / "specs" / "research.md").write_text("### Iteración B1\n### Iteración B2\n", encoding="utf-8")
        checker = GitAnnotationChecker(repo, "specs/research.md")
        assert checker.annotated_before(git(repo, "rev-parse", "HEAD"), "B2", "2999-01-01T00:00:00+00:00") is False


class TestRecordsHelpers:
    """G1(b) y EX desde los turnos registrados de una ejecución (lo que usa `arnes tuning-criterion`)."""

    def _record(self, index: int, turn: int, gold: str, restricted: dict | None, ex: int = 1):
        from schema_agent.models import ConfigOutput, Execution, TurnRecord

        details = {} if restricted is None else {"restricted": restricted}
        return TurnRecord(
            run_id="r",
            dialogue_index=index,
            db_id="concert_singer",
            turn=turn,
            input={"question": "q"},
            output=ConfigOutput(sql=gold, raw_response=gold, llm_calls=[], details=details),
            gold_sql=gold,
            execution=Execution(ok=True),
            status="ok",
            qm=ex,
            ex=ex,
        )

    def test_table_recall_from_c_min_details(self, sparc_root: Path) -> None:
        from functools import partial

        from schema_agent.data.schema import get_schema
        from schema_agent.gate.tuning import table_recall_from_records

        params = {"depth": 1, "k": 3, "fallback": "full_schema"}
        full = {"tables": {}, "full_schema": True, "params": params}
        only_singer = {"tables": {"singer": "state"}, "full_schema": False, "params": params}
        records = [
            self._record(0, 1, "SELECT count(*) FROM singer", full),
            self._record(0, 2, "SELECT name FROM singer", only_singer),
            self._record(
                0,
                3,
                "SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id",
                only_singer,
            ),
        ]
        result = table_recall_from_records(records, partial(get_schema, root=sparc_root))
        assert (result.turns, result.complete) == (2, 1)
        assert result.incomplete[0].tables == ("singer_in_concert",)

    def test_table_recall_requires_restricted_details(self, sparc_root: Path) -> None:
        from functools import partial

        from schema_agent.data.schema import get_schema
        from schema_agent.gate.tuning import table_recall_from_records

        records = [self._record(0, 1, "SELECT 1", None), self._record(0, 2, "SELECT name FROM singer", None)]
        with pytest.raises(TuningError, match="restricted"):
            table_recall_from_records(records, partial(get_schema, root=sparc_root))
