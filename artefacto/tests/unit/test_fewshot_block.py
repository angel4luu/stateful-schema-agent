"""Example block contains data and sits next to the current question."""

import pytest

from schema_agent.configs.a0 import ConfigA0
from schema_agent.configs.stateful import CMin
from schema_agent.fewshot.block import insert_block, render_block
from schema_agent.fewshot.types import FewshotVariant, Retrieval, RetrievalItem
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput
from unit._schemas import make_schema


def test_render_order_and_context() -> None:
    retrieval = Retrieval(
        FewshotVariant.V1,
        "followup",
        (
            RetrievalItem(1, 2, "a", 0.9, "near", "sql near", "old", "sql old"),
            RetrievalItem(2, 2, "b", 0.3, "far", "sql far", "before", "sql before"),
        ),
    )
    block = render_block(retrieval, "Examples from other databases:")
    assert block.startswith("Examples from other databases:")
    assert block.index("Question: far") < block.index("Question: near")
    assert "Previous question: old" in block and "Previous SQL: sql old" in block
    first = Retrieval(FewshotVariant.V1, "first", (RetrievalItem(1, 1, "a", 0.9, "q", "sql"),))
    assert "Previous question:" not in render_block(first, "Examples from other databases:")
    assert render_block(Retrieval(FewshotVariant.V1, "first", ()), "header") == ""


def test_insert_anchor() -> None:
    ti = TurnInput(1, [], [], "hello", "CREATE TABLE x(a);", "db")
    prompt = ConfigA0(FakeClient(model="simulado")).build_prompt(ti)
    augmented = insert_block(prompt, "EXAMPLE")
    assert augmented.index("EXAMPLE") < augmented.index("Current question: hello")
    assert insert_block(prompt, "") == prompt
    with pytest.raises(ValueError):
        insert_block("nothing", "EXAMPLE")
    with pytest.raises(ValueError):
        insert_block(prompt + prompt, "EXAMPLE")
    state = CMin(FakeClient(model="simulado"), schema_of=lambda _: make_schema())
    state.start_dialogue("concert_toy")
    state_prompt = state.build_prompt(TurnInput(1, [], [], "hello", make_schema().ddl, "concert_toy"))
    state_augmented = insert_block(state_prompt, "EXAMPLE")
    assert state_augmented.index("EXAMPLE") < state_augmented.index("Current question: hello")
