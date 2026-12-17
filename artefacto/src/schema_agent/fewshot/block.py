"""Render question-SQL examples adjacent to the current question (007, R3)."""

from __future__ import annotations

from schema_agent.fewshot.types import Retrieval
from schema_agent.inherit.section import ANCHOR


def render_block(retrieval: Retrieval, header: str) -> str:
    if not retrieval.items:
        return ""
    blocks = [header.strip()]
    for item in sorted(retrieval.items, key=lambda row: (row.cosine, row.dialogue_index, row.turn)):
        lines: list[str] = []
        if item.turn >= 2:
            lines.extend((f"Previous question: {item.prev_question}", f"Previous SQL: {item.prev_sql}"))
        lines.extend((f"Question: {item.question}", f"SQL: {item.sql}"))
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def insert_block(prompt: str, block: str) -> str:
    if not block:
        return prompt
    if prompt.count(ANCHOR) != 1:
        raise ValueError("generation prompt must contain exactly one Current question anchor")
    return prompt.replace(ANCHOR, f"{block}\n\n{ANCHOR}", 1)
