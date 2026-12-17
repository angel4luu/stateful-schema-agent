"""MechanismCheck: G1 sin modelo (T014; R8, SC-006)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schema_agent.context.candidates import LexicalCandidates
from schema_agent.context.views import RestrictedSchema, RestrictedSchemaView
from schema_agent.data.schema import DbSchema
from schema_agent.gate.g1 import MechanismCheck
from schema_agent.models import Dialogue
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.state import StateTracker
from schema_agent.state.types import Fallback, ItemKind, TableOrigin

from ._schemas import make_schema

SCHEMA = make_schema()


def schema_of(_db: str) -> DbSchema:
    return SCHEMA


def dlg(index: int, sqls: list[str], questions: list[str] | None = None) -> Dialogue:
    return Dialogue("train", index, "concert_toy", questions or ["q"] * len(sqls), sqls)


A = dlg(
    0,
    [
        "SELECT name FROM singer WHERE country = 'France'",
        "SELECT name, age FROM singer",
        "SELECT capacity FROM stadium",  # reinicio
        "SELECT name FROM stadium WHERE capacity > 100",
    ],
)
B = dlg(
    1,
    [
        "SELECT name FROM singer WHERE country = 'France'",
        "SELECT age FROM singer",
        "SELECT age FROM singer",
        "SELECT name, country FROM singer WHERE country = 'France'",
    ],
)
C = dlg(2, ["SELECT name FROM singer", "SELECT capacity FROM stadium", "SELECT name FROM singer"])
D = dlg(3, ["SELECT name FROM singer", "SELEC x", "SELECT name FROM singer"])


class TestCorrectness:
    def test_expected_elements_counted_by_hand(self) -> None:
        r = MechanismCheck(schema_of, theta=2).correctness([A, B])
        # A: t2 {singer, singer.name}, t3 —, t4 {stadium, stadium.capacity} = 4
        # B: t2 {singer}, t3 {singer, singer.age}, t4 {singer, name, country, valor} (j = 3 ≤ θ + 1) = 7
        assert (r.expected, r.present, r.pct, r.missing) == (11, 11, 100.0, ())

    def test_theta_limits_expected(self) -> None:
        # θ = 1: en B t4 name, country y el valor aparecieron en j = 3 > θ + 1 → no se esperan
        assert MechanismCheck(schema_of, theta=1).correctness([B]).expected == 4

    def test_reset_after_last_appearance_excludes(self) -> None:
        r = MechanismCheck(schema_of, theta=2).correctness([C])
        assert (r.expected, r.present) == (0, 0)  # singer reapareció tras el reinicio del turno 2

    def test_unparseable_reference_skipped_and_state_kept(self) -> None:
        r = MechanismCheck(schema_of, theta=2).correctness([D])
        assert (r.expected, r.present) == (2, 2)  # t3: singer y singer.name (j = 2)

    def test_detects_a_tracker_that_forgets(self) -> None:
        """Con un rastreador de θ = 1 y la comprobación de θ = 2, los elementos de j = 3 faltan."""
        check = MechanismCheck(schema_of, theta=2, tracker=lambda s: StateTracker(SqlElementExtractor(s), theta=1))
        r = check.correctness([B])
        assert (r.expected, r.present) == (7, 4)
        assert {(m.dialogue_index, m.turn, m.item[0]) for m in r.missing} == {
            (1, 4, ItemKind.COLUMN),
            (1, 4, ItemKind.VALUE),
        }
        assert len(r.missing) == 3
        json.dumps(r.to_dict())


class TestCoverage:
    def test_coverage_and_recovery_margin(self) -> None:
        predicted = [
            "SELECT name FROM singer WHERE country = 'France'",
            "SELECT age FROM singer",
            "SELECT age FROM singer",
        ]
        r = MechanismCheck(schema_of, theta=2).coverage([(B, predicted)])
        assert (r.inherited, r.covered) == (7, 7)
        # t4: name, country y el valor faltan en SQL_3 predicho y el estado los conserva
        assert (r.recovery_turns, r.recovery_elements) == (1, 3)
        assert r.pct == 100.0

    def test_predicted_history_that_loses_elements(self) -> None:
        predicted = ["SELECT capacity FROM stadium", "SELECT age FROM singer", "SELECT age FROM singer"]
        r = MechanismCheck(schema_of, theta=2).coverage([(B, predicted)])
        assert r.inherited == 7
        assert r.covered == 3  # t3 {singer, age}, t4 {singer}
        assert r.recovery_elements == 0


class TestReferenceDependency:
    """Hasta dónde se remonta cada turno (diagnóstico del ajuste de θ): elementos heredados presentes en SQL_{t−1}
    o solo en un turno anterior, con la distancia t − u de su último uso."""

    def test_counts_by_hand(self) -> None:
        d = dlg(
            0,
            [
                "SELECT name FROM singer WHERE country = 'France'",
                "SELECT age FROM singer",
                "SELECT name FROM singer WHERE country = 'France'",
            ],
        )
        r = MechanismCheck(schema_of, theta=2).reference_dependency([d])
        # t=2: heredado singer (en t−1). t=3: singer (en t−1); singer.name, singer.country y el valor (solo en t=1).
        assert (r.turns, r.inherited, r.in_previous, r.earlier_only, r.earlier_only_turns) == (2, 5, 2, 3, 1)
        assert r.distances == {2: 3}
        assert r.to_dict()["earlier_only_pct"] == pytest.approx(60.0)

    def test_unparseable_reference_skipped(self) -> None:
        d = dlg(0, ["SELECT name FROM singer", "SELEC x", "SELECT name FROM singer"])
        r = MechanismCheck(schema_of, theta=2).reference_dependency([d])
        assert r.turns == 1 and r.earlier_only == 2 and r.distances == {2: 2}


def rs(tables: dict[str, TableOrigin], full: bool = False) -> RestrictedSchema:
    return RestrictedSchema(tables=tables, full_schema=full, depth=1, k=3, fallback=Fallback.FULL_SCHEMA)


class TestTableRecall:
    def test_logged_restricted_schemas(self) -> None:
        ok = [None, rs({"singer": TableOrigin.STATE}), rs({}, full=True), rs({"stadium": TableOrigin.STATE})]
        r = MechanismCheck(schema_of, theta=2).table_recall([(A, ok)])
        assert (r.turns, r.complete, r.pct) == (3, 3, 100.0)
        bad = [None, rs({"stadium": TableOrigin.CANDIDATE}), *ok[2:]]
        r = MechanismCheck(schema_of, theta=2).table_recall([(A, bad)])
        assert (r.turns, r.complete) == (3, 2)
        assert [(m.turn, m.tables) for m in r.incomplete] == [(2, ("singer",))]

    def test_with_reference_history_and_view(self) -> None:
        view = RestrictedSchemaView(LexicalCandidates(), depth=1, k=3, fallback=Fallback.FULL_SCHEMA)
        check = MechanismCheck(schema_of, theta=2)
        r = check.restricted_recall([A], view)
        assert (r.turns, r.complete) == (3, 2)  # t3: reinicio a stadium sin pista léxica en «q»
        hinted = dlg(0, A.gold_sql, ["q", "q", "What is the capacity of each stadium?", "q"])
        assert check.restricted_recall([hinted], view).complete == 3


def test_cli_g1_only(tmp_path: Path, sparc_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from schema_agent import cli
    from schema_agent.paths import ARTEFACTO

    sample = ARTEFACTO / "resultados" / "muestras" / "s2_tuning_s2026_n60.json"
    out = tmp_path / "g1.json"
    assert cli.main(["gate"]) == 2
    assert cli.main(["gate", "--g1-only"]) == 2
    assert cli.main(["gate", "--g1-only", "--sample", str(sample), "--out", str(out)]) == 0
    first = Path(out).read_bytes()
    report = json.loads(first)
    assert report["g1a"]["passed"] is True and report["sample"]["group"] == "tuning"
    assert report["sample"]["path"] == "resultados/muestras/s2_tuning_s2026_n60.json"
    assert cli.main(["gate", "--g1-only", "--sample", str(sample), "--out", str(out)]) == 0
    assert Path(out).read_bytes() == first
    assert "G1(a) 100.00 %" in capsys.readouterr().out
