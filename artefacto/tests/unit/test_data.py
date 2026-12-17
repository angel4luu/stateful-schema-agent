"""Muestra, esquema y ejecutor SQL (T019: FR-003b, FR-004, FR-006)."""

import json
import re

import pytest

from schema_agent.data import sample as sample_mod
from schema_agent.data.sample import SampleMismatch, draw_sample, read_sample, write_sample
from schema_agent.data.schema import build_schema
from schema_agent.data.sparc import db_path, load_tables
from schema_agent.harness.sql_exec import execute


def test_sample_seed_2026_is_20_dialogues_from_20_bases_and_repeatable(sparc_root):
    a = draw_sample("train", 20, 2026, sparc_root)
    b = draw_sample("train", 20, 2026, sparc_root)
    assert a.to_dict() == b.to_dict()
    assert len(a.dialogues) == 20
    assert len({d["db_id"] for d in a.dialogues}) == 20
    assert draw_sample("train", 20, 7, sparc_root).to_dict() != a.to_dict()


def test_sample_fails_when_source_fingerprint_differs(sparc_root, tmp_path):
    s = draw_sample("train", 3, 2026, sparc_root)
    path = write_sample(s, tmp_path / "m.json")
    assert read_sample(path, sparc_root).dialogues == s.dialogues
    data = json.loads(path.read_text())
    data["source_sha256"] = "0" * 64
    path.write_text(json.dumps(data))
    with pytest.raises(SampleMismatch):
        read_sample(path, sparc_root)


def test_write_or_check_detects_changed_selection(sparc_root, tmp_path, monkeypatch):
    monkeypatch.setattr(sample_mod, "MUESTRAS", tmp_path)
    path, created = sample_mod.write_or_check("train", 3, 2026, sparc_root)
    assert created and path.exists()
    assert sample_mod.write_or_check("train", 3, 2026, sparc_root) == (path, False)
    data = json.loads(path.read_text())
    data["dialogues"][0]["index"] += 1
    path.write_text(json.dumps(data))
    with pytest.raises(SampleMismatch):
        sample_mod.write_or_check("train", 3, 2026, sparc_root)


def test_ddl_has_primary_and_foreign_keys_and_no_rows(sparc_root):
    entry = load_tables(sparc_root)["concert_singer"]
    s = build_schema("concert_singer", sparc_root)
    assert s.ddl.count("CREATE TABLE") == len(entry["table_names_original"])
    assert "PRIMARY KEY" in s.ddl
    assert "FOREIGN KEY" in s.ddl.upper() or "REFERENCES" in s.ddl.upper()
    assert "INSERT" not in s.ddl.upper()
    assert not re.search(r"\s{2,}", s.ddl.replace("\n", " "))
    assert s.fk_complement == 0


def test_executor_rejects_writes(sparc_root):
    p = db_path("concert_singer", sparc_root)
    before = execute(p, "SELECT count(*) FROM singer")
    r = execute(p, "DELETE FROM singer")
    assert not r.ok and "readonly" in r.error
    assert execute(p, "SELECT count(*) FROM singer").rows == before.rows


def test_executor_cuts_slow_query_and_caps_rows(sparc_root):
    p = db_path("concert_singer", sparc_root)
    slow = execute(
        p, "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c", timeout_s=0.5
    )
    assert slow.timed_out and not slow.ok and slow.elapsed_s < 5
    many = execute(p, "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c LIMIT 500) SELECT x FROM c")
    assert many.ok and len(many.rows) == 100
