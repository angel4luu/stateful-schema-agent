"""Offline harness run with injected bank vectors and candidate source."""

from pathlib import Path

import pytest

from schema_agent.configs.base import get_config
from schema_agent.data.schema import get_schema
from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.types import BankItem
from schema_agent.harness.estimate import estimate
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import Dialogue
from schema_agent.runlog.store import RunStore
from unit._embedders import FixedEmbedder
from unit._roots import make_root


class FixedSource:
    def candidates(self, question: str, schema: object, k: int) -> list[tuple[str, int]]:
        return [("album", k)]


@pytest.mark.parametrize("name", ["A-min-ej1", "A-min-ej2v", "A-min-estado-col-ej1", "A-min-estado-col-ej3v"])
def test_offline_run(tmp_path: Path, name: str) -> None:
    root = make_root(tmp_path / "data")
    dialogues = [
        Dialogue(
            "train",
            0,
            "toy_music",
            ["Show albums", "Count albums"],
            ["SELECT title FROM album", "SELECT count(*) FROM album"],
        )
    ]
    bank = ExampleBank(
        [
            BankItem(1, 1, "toy_shop", "show products", "SELECT product_name FROM product"),
            BankItem(
                1,
                2,
                "toy_shop",
                "count products",
                "SELECT count(*) FROM product",
                "show products",
                "SELECT product_name FROM product",
            ),
        ]
    )
    embedder = FixedEmbedder(
        {
            "show products": [1, 0],
            "count products": [1, 0],
            "show products | count products": [1, 0],
            "Show albums": [1, 0],
            "Count albums": [1, 0],
            "Show albums | Count albums": [1, 0],
        }
    )
    client = FakeClient.with_gold(dialogues)
    kwargs = dict(client=client, root=root, bank=bank, embedder=embedder)
    if "estado" in name:
        kwargs.update(source=FixedSource(), schema_of=lambda db: get_schema(db, root))
    config = get_config(name, **kwargs)
    store = RunStore(name, tmp_path / "runs", tmp_path / "res")
    run = new_run(name, config, client, {"path": "toy", "sha256": "toy"}, 1.0)
    run_dialogues(config, dialogues, store, run, OfficialMetrics(root), root, client=client)
    assert store.read_run().state == "completed"
    records = sorted(store.read_turns(), key=lambda row: row.turn)
    assert len(records) == 2
    for record in records:
        info = record.output.details["fewshot"]
        assert info["retrieval"]["items"]
        assert all(item["db_id"] != "toy_music" for item in info["retrieval"]["items"])
    baseline_name = "A-min-estado-col" if "estado" in name else "A-min"
    baseline_kwargs = {"client": client, "root": root}
    if "estado" in name:
        baseline_kwargs.update(source=FixedSource(), schema_of=lambda db: get_schema(db, root))
    baseline = get_config(baseline_name, **baseline_kwargs)
    assert estimate(config, client, dialogues, root).upper_usd >= estimate(baseline, client, dialogues, root).upper_usd
    assert records[1].output.details["fewshot"]["retrieval"]["items"][0]["turn"] == 2
    assert records[1].output.details["fewshot"]["retrieval"]["items"][0]["prev_question"] == "show products"
    assert records[1].output.details["fewshot"]["retrieval"]["items"][0]["prev_sql"] == (
        "SELECT product_name FROM product"
    )


def test_value_fix_is_logged_in_run(tmp_path: Path) -> None:
    root = make_root(tmp_path / "data")
    dialogues = [
        Dialogue(
            "train",
            0,
            "toy_music",
            ["Show album Uno"],
            ["SELECT title FROM album WHERE title = 'Uno'"],
        )
    ]
    bank = ExampleBank([BankItem(1, 1, "toy_shop", "show products", "SELECT product_name FROM product")])
    embedder = FixedEmbedder({"show products": [1, 0], "Show album Uno": [1, 0]})
    client = FakeClient(model="simulado", fixed_sql="SELECT title FROM album WHERE title = 'uno'")
    config = get_config("A-min-ej1v", client=client, root=root, bank=bank, embedder=embedder)
    store = RunStore("values", tmp_path / "runs", tmp_path / "res")
    run = new_run("values", config, client, {"path": "toy", "sha256": "toy"}, 1.0)
    run_dialogues(config, dialogues, store, run, OfficialMetrics(root), root, client=client)
    row = store.read_turns()[0]
    assert row.output.sql == "SELECT title FROM album WHERE title = 'Uno'"
    assert row.output.details["fewshot"]["value_fixes"][0]["status"] == "replaced"
