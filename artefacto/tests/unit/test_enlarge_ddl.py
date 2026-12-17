"""T011 (005, FR-001; R3 pasos 3–4): nombres prefijados y DDL de las tablas de distracción."""

import sqlite3

import pytest

from schema_agent.scale.enlarge import check_names, prefixed, rewrite_ddl

COLUMNS = [("Singer_ID", "int", 1), ("Name", "text", 0), ("Concert_ID", "int", 0), ("Stadium_ID", "int", 0)]
FKS = [("Concert_ID", "concert", "concert_ID"), ("Stadium_ID", "stadium", "Stadium_ID")]


def test_prefixed_lowercase():
    assert prefixed("concert_singer", "Singer") == "concert_singer__singer"


def test_rewrite_renames_table_and_included_references():
    renames = {"concert": "concert_singer__concert"}
    ddl = rewrite_ddl("concert_singer__singer", COLUMNS, FKS, renames)
    assert ddl.startswith('CREATE TABLE "concert_singer__singer"')
    assert 'REFERENCES "concert_singer__concert"' in ddl
    assert "stadium" not in ddl.lower().split("primary key")[-1]
    assert ddl.count("FOREIGN KEY") == 1  # la clave hacia una tabla no incluida se elimina


def test_rewrite_keeps_types_and_primary_key_and_is_valid_sqlite():
    ddl = rewrite_ddl("x__singer", COLUMNS, [], {})
    conn = sqlite3.connect(":memory:")
    conn.execute(ddl)
    info = conn.execute('PRAGMA table_info("x__singer")').fetchall()
    assert [(r[1], r[2].lower(), r[5]) for r in info] == [(c, t, pk) for c, t, pk in COLUMNS]


def test_composite_primary_key():
    ddl = rewrite_ddl("x__t", [("a", "int", 1), ("b", "int", 2)], [], {})
    conn = sqlite3.connect(":memory:")
    conn.execute(ddl)
    assert [r[5] for r in conn.execute('PRAGMA table_info("x__t")')] == [1, 2]


def test_no_reference_to_original_tables():
    with pytest.raises(ValueError):
        check_names(original=["singer", "concert"], added=["concert_singer__singer", "singer"])


def test_collision_with_original_is_error():
    with pytest.raises(ValueError):
        check_names(original=["a__b"], added=["a__b"])
    with pytest.raises(ValueError):
        check_names(original=["x"], added=["a__b", "a__b"])
    check_names(original=["x"], added=["a__b", "a__c"])
