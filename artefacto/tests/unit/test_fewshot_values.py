"""Literal lookup is conservative and read-only."""

import sqlite3
from pathlib import Path

from schema_agent.fewshot.values import ValueFixer
from unit._schemas import make_schema


def test_value_statuses(tmp_path: Path) -> None:
    db = tmp_path / "toy.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE singer (name TEXT)")
        conn.executemany("INSERT INTO singer VALUES (?)", [("Alice",), ("BOB",), ("Case",), ("case",)])
    fixer = ValueFixer(db, make_schema())
    for literal, status in [
        ("alice", "replaced"),
        ("Alice", "exact"),
        (" Alice ", "replaced"),
        ("missing", "no_match"),
        ("CASE", "ambiguous"),
    ]:
        fixed, changes = fixer.fix(f"SELECT name FROM singer WHERE name = '{literal}'")
        assert changes[0].status == status
        assert (fixed != f"SELECT name FROM singer WHERE name = '{literal}'") == (status == "replaced")
    fixed, changes = fixer.fix("SELECT name FROM singer WHERE name IN ('alice', 'bob')")
    assert [x.status for x in changes] == ["replaced", "replaced"]
    assert "Alice" in fixed and "BOB" in fixed
    for op in ("!=", "<>"):
        assert fixer.fix(f"SELECT name FROM singer WHERE name {op} 'alice'")[1][0].status == "replaced"
    assert fixer.fix('SELECT name FROM singer AS T1 WHERE T1.name = "alice"')[1][0].status == "replaced"
    sql = "SELECT name FROM singer WHERE name LIKE 'alice%'"
    assert fixer.fix(sql)[0] == sql
    sql = "SELECT ??? FROM singer"
    fixed, changes = fixer.fix(sql)
    assert fixed == sql and changes[0].status == "unparseable"


def test_alias_ambiguity_dates_and_missing_database(tmp_path: Path) -> None:
    db = tmp_path / "toy.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE singer (name TEXT)")
        conn.execute("CREATE TABLE stadium (name TEXT)")
        conn.execute("INSERT INTO singer VALUES ('Alice')")
    fixer = ValueFixer(db, make_schema())
    assert fixer.fix("SELECT T1.name FROM singer AS T1 WHERE T1.name = 'alice'")[1][0].status == "replaced"
    ambiguous = "SELECT singer.name FROM singer JOIN stadium ON 1 = 1 WHERE name = 'alice'"
    assert fixer.fix(ambiguous)[0] == ambiguous
    assert fixer.fix(ambiguous)[1][0].status == "no_table"
    for sql in (
        "SELECT name FROM singer WHERE name = '2026-12-09'",
        "SELECT name FROM singer WHERE name = 12",
        "SELECT name FROM singer WHERE name LIKE 'alice%'",
    ):
        assert fixer.fix(sql) == (sql, [])
    assert (
        ValueFixer(tmp_path / "absent.sqlite", make_schema())
        .fix("SELECT name FROM singer WHERE name = 'alice'")[1][0]
        .status
        == "unparseable"
    )
