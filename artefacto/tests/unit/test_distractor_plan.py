"""T010 (005, FR-001, FR-002; R3 pasos 1–3): orden de las tablas de distracción, determinista y anidado."""

import pytest

from schema_agent.scale.enlarge import DistractorPlan, distractor_order
from schema_agent.scale.levels import Level

TABLES = {
    "a": ["a1", "a2"],
    "b": ["b1", "b2", "b3"],
    "c": ["c1"],
    "d": ["d1", "d2", "d3", "d4"],
    "rescue_db": ["r1"],
}
POOL = ("a", "b", "c", "d")  # sin bases del grupo de rescate


class TestOrder:
    def test_deterministic(self):
        assert distractor_order("a", POOL, TABLES, seed=2026) == distractor_order("a", POOL, TABLES, seed=2026)

    def test_excludes_target_and_outside_pool(self):
        order = distractor_order("a", POOL, TABLES, seed=2026)
        sources = {db for db, _ in order}
        assert sources == {"b", "c", "d"}
        assert "rescue_db" not in sources

    def test_whole_source_dbs_in_table_order(self):
        order = distractor_order("a", POOL, TABLES, seed=2026)
        by_db = {}
        for db, t in order:
            by_db.setdefault(db, []).append(t)
        assert all(by_db[db] == TABLES[db] for db in by_db)
        dbs = [db for db, _ in order]
        assert dbs == sorted(dbs, key=dbs.index)  # cada base contigua

    def test_depends_on_target_and_seed(self):
        orders = {distractor_order(t, POOL, TABLES, seed=s) for t in ("a", "b") for s in (2026, 7)}
        assert len(orders) > 1


class TestPlan:
    def plan(self, target="a"):
        return DistractorPlan.build(target, POOL, TABLES, seed=2026)

    def test_take_completes_total(self):
        p = self.plan()
        assert len(p.take(5, n_original=2)) == 3

    def test_levels_are_nested(self):
        p = DistractorPlan.build("a", POOL, {**TABLES, "d": [f"d{i}" for i in range(120)]}, seed=2026)
        small, mid, big = (p.take(Level(lv), n_original=2) for lv in ("n20", "n50", "n100"))
        assert len(small) == 18 and len(mid) == 48 and len(big) == 98
        assert mid[: len(small)] == small and big[: len(mid)] == mid

    def test_empty_when_target_already_large(self):
        assert self.plan().take(2, n_original=2) == ()
        assert self.plan().take(1, n_original=2) == ()

    def test_not_enough_tables_is_error(self):
        with pytest.raises(ValueError):
            self.plan().take(100, n_original=2)
