"""Render variant instructions into a frozen generation prompt (006, R4)."""

from __future__ import annotations

from pathlib import Path

from schema_agent.inherit.types import Action, Decision, Enumeration, InheritVariant

PROMPTS = Path(__file__).parent / "prompts"
ANCHOR = "Current question: "
FROZEN_FINAL = "Answer only with the SQL query, with no explanation."
FINAL_MARKER = "FINAL INSTRUCTION: "


def section_path(variant: InheritVariant) -> Path:
    return PROMPTS / f"seccion_{variant.value.lower()}.txt"


def maximal_decision(en: Enumeration) -> Decision:
    """Estimate a section with the longest action label and explicit replacement text."""
    return Decision(
        {item.id: Action.CHANGE for item in en.constraints},
        {item.id: item.text for item in en.constraints},
        True,
        None,
        "",
    )


def render_section(variant: InheritVariant, en: Enumeration, decision: Decision | None) -> str:
    template = section_path(variant).read_text(encoding="utf-8").strip()
    constraints = "\n".join(f"{item.id}: {item.kind.value} {item.text}" for item in en.constraints)
    labels = decision or maximal_decision(en)
    decisions = "\n".join(
        f"{item.id}: {item.kind.value} {item.text} -> {labels.labels[item.id].value}"
        + (f": {labels.changes[item.id]}" if labels.labels[item.id] is Action.CHANGE else "")
        for item in en.constraints
    )
    return template.format(constraints=constraints, decisions=decisions)


def insert_section(prompt: str, section: str, variant: InheritVariant = InheritVariant.V1) -> str:
    if prompt.count(ANCHOR) != 1:
        raise ValueError("generation prompt must contain exactly one Current question anchor")
    if variant is InheritVariant.V2:
        if prompt.count(FROZEN_FINAL) != 1 or section.count(FINAL_MARKER) != 1:
            raise ValueError("V2 requires a unique final instruction")
        body, final = section.split(FINAL_MARKER, 1)
        section = body.rstrip()
        prompt = prompt.replace(FROZEN_FINAL, final.strip())
    return prompt.replace(ANCHOR, f"{section}\n\n{ANCHOR}", 1)
