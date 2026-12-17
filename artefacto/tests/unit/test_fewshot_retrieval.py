"""Cosine retrieval and exclusion contract."""

from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.retrieval import ExampleRetriever
from schema_agent.fewshot.types import BankItem, FewshotVariant
from schema_agent.models import TurnInput
from unit._embedders import FixedEmbedder


def test_groups_ranking_exclusion_and_query() -> None:
    items = [
        BankItem(1, 1, "other", "one", "sql1"),
        BankItem(2, 1, "other2", "two", "sql2"),
        BankItem(3, 1, "current", "three", "sql3"),
        BankItem(1, 2, "other", "follow", "sql4", "one", "sql1"),
    ]
    bank = ExampleBank(items)
    emb = FixedEmbedder(
        {
            "one": [1, 0],
            "two": [1, 0],
            "three": [1, 0],
            "one | follow": [1, 0],
            "ask": [1, 0],
            "old | ask": [1, 0],
        }
    )
    first = ExampleRetriever(bank, emb, FewshotVariant.V1).retrieve(TurnInput(1, [], [], "ask", "", "current"))
    assert first.group == "first" and first.short
    assert [(x.dialogue_index, x.turn) for x in first.items] == [(1, 1), (2, 1)]
    second = ExampleRetriever(bank, emb, FewshotVariant.V3).retrieve(
        TurnInput(2, ["old"], ["unrelated predicted SQL"], "ask", "", "current")
    )
    assert second.group == "followup" and second.items[0].prev_sql == "sql1"
    assert ("SEMANTIC_SIMILARITY", "old | ask") in emb.requested
    assert "one | follow" in ExampleRetriever(bank, emb, FewshotVariant.V3).texts()
    assert (
        len(ExampleRetriever(bank, emb, FewshotVariant.V2).retrieve(TurnInput(1, [], [], "ask", "", "current")).items)
        == 2
    )


def test_v2_takes_six_by_descending_cosine() -> None:
    items = [BankItem(i, 1, f"db{i}", f"q{i}", "SELECT 1") for i in range(7)]
    items.append(BankItem(7, 1, "current", "excluded", "SELECT 1"))
    vectors = {f"q{i}": [10 - i, i + 1] for i in range(7)}
    vectors.update({"excluded": [100, 0], "ask": [1, 0]})
    result = ExampleRetriever(ExampleBank(items), FixedEmbedder(vectors), FewshotVariant.V2).retrieve(
        TurnInput(1, [], [], "ask", "", "current")
    )
    assert len(result.items) == 6 and not result.short
    assert [item.dialogue_index for item in result.items] == list(range(6))
