"""Parse and request one model decision per inherited constraint (006, R5)."""

from __future__ import annotations

import hashlib
import re

from schema_agent.configs.p import numbered
from schema_agent.inherit.types import Action, Decision, Enumeration, EnumerationStatus
from schema_agent.llm.client import LLMClient
from schema_agent.llm.fake import FakeClient
from schema_agent.models import LLMCall, TurnInput

_LINE = re.compile(r"^\s*([Rr]\d+\.[Cc]\d+|[Cc]\d+)\s*:\s*([A-Za-z]+)(?:\s*:\s*(.*))?\s*$")
_FENCE = re.compile(r"^```[A-Za-z]*\s*\n(?P<body>.*?)\n?```\s*$", re.DOTALL)


class DecisionParser:
    """Require exactly one recognized action for every enumerated ID."""

    @staticmethod
    def parse(text: str, en: Enumeration) -> Decision:
        raw = text or ""
        body = raw.strip()
        match = _FENCE.fullmatch(body)
        if match:
            body = match.group("body").strip()
        # V2 places the SQL in a fenced block after the decision lines.
        body = re.split(r"```\s*sql\b", body, maxsplit=1, flags=re.IGNORECASE)[0].strip()
        if not body:
            return Decision(valid=False, reason="empty", raw=raw)
        expected = {item.id.upper(): item.id for item in en.constraints}
        labels: dict[str, Action] = {}
        changes: dict[str, str] = {}
        reason: str | None = None
        for line in body.splitlines():
            if not line.strip():
                continue
            found = _LINE.fullmatch(line)
            if not found:
                reason = "label"
                break
            key = found.group(1).upper()
            if key not in expected:
                reason = "extra"
                break
            canonical = expected[key]
            if canonical in labels:
                reason = "duplicate"
                break
            try:
                action = Action(found.group(2).lower())
            except ValueError:
                reason = "label"
                break
            change = (found.group(3) or "").strip()
            if action is Action.CHANGE and not change:
                reason = "empty"
                break
            if action is not Action.CHANGE and change:
                reason = "label"
                break
            labels[canonical] = action
            if action is Action.CHANGE:
                changes[canonical] = change
        if reason is None and set(labels) != set(expected.values()):
            reason = "missing"
        return Decision(labels, changes, reason is None, reason, raw)


class DecisionStep:
    def __init__(self, client: LLMClient, template: str) -> None:
        self.client = client
        self.template = template

    def build_prompt(self, ti: TurnInput, en: Enumeration) -> str:
        if en.status is not EnumerationStatus.OK:
            raise ValueError("decision requires enumerated constraints")
        constraints = "\n".join(f"{item.id}: {item.kind.value} {item.text}" for item in en.constraints)
        return self.template.format(
            previous_questions=numbered(ti.previous_questions),
            previous_sql=en.previous_sql,
            question=ti.question,
            constraints=constraints,
        )

    def decide(self, ti: TurnInput, en: Enumeration) -> tuple[Decision, LLMCall]:
        prompt = self.build_prompt(ti, en)
        if type(self.client) is FakeClient:
            # The offline fake selects answers by a matching prompt suffix. Supply a deterministic
            # decision response so its actual raw output follows the same parser contract.
            marker = "SIMULATED_DECISION_" + hashlib.sha256(prompt.encode()).hexdigest()
            response = "\n".join(f"{item.id}: keep" for item in en.constraints)
            fake = self.client
            fake.answers[marker] = response
            try:
                text, call = fake.generate(f"{prompt}\n{marker}")
            finally:
                del fake.answers[marker]
        else:
            text, call = self.client.generate(prompt)
        return DecisionParser.parse(text, en), call
