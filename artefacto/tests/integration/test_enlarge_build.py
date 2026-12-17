"""T014 (005, FR-001–FR-003; contracts/ampliacion.md): construcción de una raíz ampliada de juguete."""

import json
import sqlite3

import pytest

from schema_agent.scale.enlarge import SchemaEnlarger
from schema_agent.scale.levels import Level
from unit._roots import TOY, make_root

BIG = {
    **TOY,
    "toy_shop": {"product": (["product_id", "product_name", "price"], [(i, f"p{i}", i) for i in range(1, 12001)])},
}
POOL = ("toy_music", "toy_zoo", "toy_shop")


def enlarger(src, out, row_cap=10_000):
    return SchemaEnlarger(sparc_root=src, out_base=out, pool=POOL, seed=2026, totals={Level.n20: 6}, row_cap=row_cap)


@pytest.fixture
def built(tmp_path):
    src = make_root(tmp_path / "sparc", BIG)
    out = tmp_path / "ampliado"
    manifest = enlarger(src, out).build(Level.n20, ["toy_music"])
    return src, out / "n20", manifest


def rows(path, table):
    conn = sqlite3.connect(path)
    try:
        return conn.execute(f'SELECT * FROM "{table}" ORDER BY rowid').fetchall()
    finally:
        conn.close()


def test_structure(built):
    _src, root, manifest = built
    assert (root / "tables.json").is_file() and (root / "train.json").exists()
    db = root / "database" / "toy_music" / "toy_music.sqlite"
    names = [r[0] for r in sqlite3.connect(db).execute("SELECT name FROM sqlite_master WHERE type='table'")]
    assert len(names) == 6
    assert names[:2] == ["band", "album"]
    assert all("__" in n for n in names[2:])
    entry = next(e for e in json.loads((root / "tables.json").read_text()) if e["db_id"] == "toy_music")
    assert entry["table_names_original"] == names
    assert manifest["level"] == "n20" and manifest["dbs"][0]["db_id"] == "toy_music"


def test_original_tables_intact(built):
    src, root, _ = built
    orig = src / "database" / "toy_music" / "toy_music.sqlite"
    new = root / "database" / "toy_music" / "toy_music.sqlite"
    for t in ("band", "album"):
        assert rows(orig, t) == rows(new, t)


def test_row_cap_recorded(tmp_path):
    src = make_root(tmp_path / "sparc", BIG)
    m = enlarger(src, tmp_path / "out", row_cap=100).build(Level.n20, ["toy_music"])
    db = m["dbs"][0]
    if "toy_shop__product" in db["added"]:
        assert db["truncated"] == ["toy_shop__product"]
        assert (
            len(rows(tmp_path / "out" / "n20" / "database" / "toy_music" / "toy_music.sqlite", "toy_shop__product"))
            == 100
        )


def test_rebuild_same_hashes_and_refuses_other(built, tmp_path):
    src, root, manifest = built
    again = enlarger(src, root.parent).build(Level.n20, ["toy_music"])
    assert again == manifest
    with pytest.raises(ValueError):
        SchemaEnlarger(src, root.parent, POOL, seed=7, totals={Level.n20: 6}).build(Level.n20, ["toy_music"])


def test_atomic_on_failure(tmp_path):
    src = make_root(tmp_path / "sparc")
    out = tmp_path / "out"
    with pytest.raises(ValueError):  # no hay tablas suficientes para 500
        SchemaEnlarger(src, out, POOL, seed=2026, totals={Level.n20: 500}).build(Level.n20, ["toy_music"])
    assert not (out / "n20").exists()
