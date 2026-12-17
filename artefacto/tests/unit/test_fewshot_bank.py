"""Bank only uses SParC train and excludes tuning dialogues."""

import json
from pathlib import Path

import pytest

from schema_agent.data.sparc import split_path
from schema_agent.fewshot.bank import ExampleBank


def test_bank_groups_context_and_hash(tmp_path: Path) -> None:
    (tmp_path / "train.json").write_text(
        json.dumps(
            [
                {
                    "database_id": "a",
                    "interaction": [
                        {"utterance": "one", "query": "select 1"},
                        {"utterance": "two", "query": "select 2"},
                    ],
                },
                {"database_id": "b", "interaction": [{"utterance": "three", "query": "select 3"}]},
            ]
        )
    )
    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps({"dialogues": [{"index": 1, "db_id": "b", "n_turns": 1}]}))
    bank = ExampleBank.load([sample], root=tmp_path)
    assert [(item.dialogue_index, item.turn) for item in bank.items] == [(0, 1), (0, 2)]
    assert bank.first[0].question == "one"
    assert bank.followup[0].prev_question == "one"
    assert bank.followup[0].prev_sql == "select 1"
    assert bank.sha256 == ExampleBank.load([sample], root=tmp_path).sha256
    assert bank.sha256 != ExampleBank.load([], root=tmp_path).sha256


@pytest.mark.skipif(not split_path("train").exists(), reason="SParC train is unavailable")
def test_real_train_counts() -> None:
    sample = Path(__file__).parents[2] / "resultados/muestras/s2_tuning_s2026_n225.json"
    bank = ExampleBank.load([sample])
    assert bank.dialogue_count == 2809
    assert len({item.dialogue_index for item in bank.items}) == 2805
    assert len(bank.items) == 8245
    assert bank.database_count == 130
    excluded = {d["index"] for d in json.loads(sample.read_text())["dialogues"]}
    assert all(item.dialogue_index not in excluded for item in bank.items)
