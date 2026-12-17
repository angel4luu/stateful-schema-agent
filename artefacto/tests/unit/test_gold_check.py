"""T013 (005, FR-003; R4): el SQL de referencia devuelve lo mismo en la base original y en la ampliada."""

import json

from schema_agent.models import Dialogue
from schema_agent.scale.goldcheck import GoldCheck, same_result

from ._roots import TOY, TOY_FKS, make_root


class TestSameResult:
    def test_unordered_multiset(self):
        assert same_result([[1], [2]], [[2], [1]], ordered=False)
        assert not same_result([[1], [1]], [[1], [2]], ordered=False)

    def test_ordered(self):
        assert same_result([[1], [2]], [[1], [2]], ordered=True)
        assert not same_result([[1], [2]], [[2], [1]], ordered=True)


def dialogues():
    return [
        Dialogue(split="train", index=0, db_id="toy_music", questions=["q1", "q2"],
                 gold_sql=["SELECT title FROM album", "SELECT title FROM album ORDER BY title"]),
        Dialogue(split="train", index=1, db_id="toy_music", questions=["q1"], gold_sql=["SELECT nope FROM album"]),
    ]  # fmt: skip


def test_identical_roots_have_no_mismatches(tmp_path):
    a = make_root(tmp_path / "a")
    b = make_root(tmp_path / "b", {**TOY, "toy_music": {**TOY["toy_music"], "toy_zoo__pen": (["pen_id"], [(1,)])}})
    report = GoldCheck(a, b).run("n20", dialogues())
    assert report.turns_checked == 3
    assert report.mismatches == 0
    assert report.errors_original == 1 and report.errors_enlarged == 1
    assert "rows" not in json.dumps(report.to_dict())


def test_detects_mismatch(tmp_path):
    a = make_root(tmp_path / "a")
    changed = {**TOY, "toy_music": {**TOY["toy_music"], "album": (["album_id", "title", "band_id"], [(1, "X", 1)])}}
    b = make_root(tmp_path / "b", changed, TOY_FKS)
    report = GoldCheck(a, b).run("n20", dialogues())
    assert report.mismatches == 2
    assert report.mismatch_refs == [[0, 1], [0, 2]]
