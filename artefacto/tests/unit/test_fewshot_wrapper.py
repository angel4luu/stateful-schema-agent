"""Generation wrapper adds examples and optional value lookup."""

import sqlite3
from pathlib import Path

from schema_agent.configs.a0 import ConfigA0
from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.retrieval import ExampleRetriever
from schema_agent.fewshot.types import BankItem, FewshotVariant
from schema_agent.fewshot.values import ValueFixer
from schema_agent.fewshot.wrapper import FewshotWrapper
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput
from unit._embedders import FixedEmbedder
from unit._schemas import make_schema


def test_one_generation_and_retrieval_cache() -> None:
    client = FakeClient(model="simulado")
    emb = FixedEmbedder({"example": [1, 0], "question": [1, 0]})
    retriever = ExampleRetriever(ExampleBank([BankItem(0, 1, "other", "example", "SELECT 1")]), emb, FewshotVariant.V1)
    wrapper = FewshotWrapper(ConfigA0(client), client, retriever, None)
    ti = TurnInput(1, [], [], "question", "CREATE TABLE t (x TEXT);", "db")
    assert "Examples from other databases:" in wrapper.build_prompt(ti)
    out = wrapper.answer(ti)
    assert client.calls == 1
    assert set(out.details["fewshot"]) == {"variant", "k", "bank_sha256", "retrieval", "value_fixes", "latency_ms"}
    assert out.details["fewshot"]["value_fixes"] == []
    requested = len(emb.requested)
    wrapper.build_prompt(ti)
    assert len(emb.requested) == requested
    wrapper.start_dialogue("db")
    wrapper.build_prompt(ti)
    assert len(emb.requested) > requested


def test_generation_value_fix(tmp_path: Path) -> None:
    db = tmp_path / "toy.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE singer (name TEXT)")
        conn.execute("INSERT INTO singer VALUES ('Alice')")
    client = FakeClient(model="simulado", fixed_sql="SELECT name FROM singer WHERE name = 'alice'")
    emb = FixedEmbedder({"example": [1, 0], "question": [1, 0]})
    retriever = ExampleRetriever(ExampleBank([BankItem(0, 1, "other", "example", "SELECT 1")]), emb, FewshotVariant.V1)
    wrapper = FewshotWrapper(ConfigA0(client), client, retriever, lambda _: ValueFixer(db, make_schema()))
    out = wrapper.answer(TurnInput(1, [], [], "question", "CREATE TABLE singer(name TEXT);", "db"))
    assert "'Alice'" in out.sql
    assert out.details["fewshot"]["value_fixes"][0]["status"] == "replaced"
    assert out.details["fewshot"]["value_fixes"][0]["stage"] == "generation"
