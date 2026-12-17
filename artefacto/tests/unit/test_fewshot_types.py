"""Contracts for example and value records."""

import pytest

from schema_agent.fewshot.types import BankItem, FewshotVariant, Retrieval, RetrievalItem, ValueFix


def test_variants() -> None:
    assert [(v.value, v.k) for v in FewshotVariant] == [("V1", 3), ("V2", 6), ("V3", 3)]
    assert FewshotVariant.V1.query_text("now", "before") == "now"
    assert FewshotVariant.V2.query_text("now", "before") == "now"
    assert FewshotVariant.V3.query_text("now", "before") == "before | now"
    assert FewshotVariant.V3.query_text("now", None) == "now"


def test_bank_item_context() -> None:
    first = BankItem(1, 1, "db", "q", "select 1")
    assert set(first.to_dict()) == {"dialogue_index", "turn", "db_id", "question", "sql", "prev_question", "prev_sql"}
    assert first.prev_question is None
    followup = BankItem(1, 2, "db", "q2", "select 2", "q", "select 1")
    assert followup.prev_sql == "select 1"
    with pytest.raises(ValueError):
        BankItem(1, 2, "db", "q2", "select 2")
    with pytest.raises(ValueError):
        BankItem(1, 1, "db", "q", "select 1", "old", "select 0")


def test_retrieval_limits_and_serialization() -> None:
    row = RetrievalItem(1, 1, "db", 0.8)
    retrieval = Retrieval(FewshotVariant.V1, "first", (row,))
    assert retrieval.short is True
    assert set(retrieval.to_dict()) == {"variant", "group", "items", "short"}
    assert set(row.to_dict()) == {"dialogue_index", "turn", "db_id", "cosine"}
    with pytest.raises(ValueError):
        Retrieval(FewshotVariant.V1, "other", ())
    with pytest.raises(ValueError):
        Retrieval(FewshotVariant.V1, "first", (row,) * 4)


def test_value_fix_status() -> None:
    fix = ValueFix("generation", "people.name", "alice", "Alice", "replaced")
    assert fix.to_dict() == {
        "stage": "generation",
        "column": "people.name",
        "literal": "alice",
        "value": "Alice",
        "status": "replaced",
    }
    with pytest.raises(ValueError):
        ValueFix("generation", "people.name", "alice", None, "replaced")
    with pytest.raises(ValueError):
        ValueFix("generation", "people.name", "alice", "Alice", "exact")
    with pytest.raises(ValueError):
        ValueFix("other", "people.name", "alice", None, "exact")
