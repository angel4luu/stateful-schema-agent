"""Single-call configuration wrapper for inherited constraints (006, R1/R6)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from schema_agent.agentic.config import SingleCallConfig
from schema_agent.configs.p import extract_sql
from schema_agent.configs.stateful import StatefulConfig
from schema_agent.inherit.constraints import ConstraintEnumerator
from schema_agent.inherit.decision import DecisionParser, DecisionStep
from schema_agent.inherit.section import insert_section, maximal_decision, render_section, section_path
from schema_agent.inherit.types import Decision, Enumeration, EnumerationStatus, InheritVariant
from schema_agent.llm.client import LLMClient
from schema_agent.models import ConfigOutput, LLMCall, TurnInput

PROMPTS = Path(__file__).parent / "prompts"
DECISION_PATH = PROMPTS / "decision.txt"
DecisionCache = dict[str, tuple[Decision, LLMCall | None]]


def text_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def module_hashes(variant: InheritVariant) -> str:
    paths = [section_path(variant)]
    if variant is not InheritVariant.V2:
        paths.insert(0, DECISION_PATH)
    return "".join(text_sha256(path) for path in paths)


class InheritWrapper:
    """Adds one decision call before generation in V1/V3; V2 decides within generation."""

    def __init__(
        self,
        inner: SingleCallConfig,
        client: LLMClient,
        variant: InheritVariant,
        enumerator_for: Callable[[str], ConstraintEnumerator],
        cache: DecisionCache | None = None,
    ) -> None:
        self.inner = inner
        self.client = client
        self.variant = variant
        self.enumerator_for = enumerator_for
        self.cache: DecisionCache = cache if cache is not None else {}
        self.decision_step = DecisionStep(client, DECISION_PATH.read_text(encoding="utf-8"))
        self.prompt_sha256 = hashlib.sha256((inner.prompt_sha256 + module_hashes(variant)).encode()).hexdigest()
        self.params_sha256 = inner.params_sha256
        self.last_inherit: dict[str, Any] | None = None

    def start_dialogue(self, db_id: str) -> None:
        self.inner.start_dialogue(db_id)
        self.cache.clear()
        self.last_inherit = None

    @staticmethod
    def _key(ti: TurnInput) -> str:
        payload = [ti.db_id, ti.turn, ti.previous_questions, ti.previous_predicted_sql, ti.question]
        return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()

    def _base(self, ti: TurnInput) -> tuple[str, dict[str, Any]]:
        if isinstance(self.inner, StatefulConfig):
            return self.inner._prepare(ti)
        return self.inner.build_prompt(ti), {}

    def _enumerate(self, ti: TurnInput) -> Enumeration:
        return self.enumerator_for(ti.db_id).enumerate(ti)

    def _prompt(self, base: str, en: Enumeration, decision: Decision | None) -> str:
        if en.status is not EnumerationStatus.OK or (decision is not None and not decision.valid):
            return base
        return insert_section(base, render_section(self.variant, en, decision), self.variant)

    def build_prompt(self, ti: TurnInput) -> str:
        base, _ = self._base(ti)
        en = self._enumerate(ti)
        if en.status is not EnumerationStatus.OK:
            return base
        if self.variant is InheritVariant.V2:
            return self._prompt(base, en, None)
        cached = self.cache.get(self._key(ti))
        decision = cached[0] if cached else maximal_decision(en)
        return self._prompt(base, en, decision)

    def decision_prompt_bound(self, ti: TurnInput) -> str | None:
        """Upper-bound decision input for budget reservation, without a model call."""
        en = self._enumerate(ti)
        if self.variant is InheritVariant.V2 or en.status is not EnumerationStatus.OK or self._key(ti) in self.cache:
            return None
        return self.decision_step.build_prompt(ti, en)

    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        ti = turn_input
        base, details = self._base(ti)
        en = self._enumerate(ti)
        decision: Decision | None = None
        decision_call: LLMCall | None = None
        reused = False
        calls: list[LLMCall] = []
        if en.status is EnumerationStatus.OK and self.variant is not InheritVariant.V2:
            key = self._key(ti)
            cached = self.cache.get(key)
            if cached is not None:
                decision, _ = cached
                reused = True
            else:
                decision, decision_call = self.decision_step.decide(ti, en)
                self.cache[key] = (decision, decision_call)
                calls.append(decision_call)
        prompt = self._prompt(base, en, decision)
        text, generation_call = self.client.generate(prompt)
        calls.append(generation_call)
        if en.status is EnumerationStatus.OK and self.variant is InheritVariant.V2:
            decision = DecisionParser.parse(text, en)
        applied = en.status is EnumerationStatus.OK and (
            self.variant is InheritVariant.V2 or bool(decision and decision.valid)
        )
        skip_reason = (
            None if applied else ("invalid_decision" if en.status is EnumerationStatus.OK else en.status.value)
        )
        inherit = {
            "variant": self.variant.value,
            "enumeration": en.to_dict(),
            "decision": decision.to_dict() if decision is not None else None,
            "applied": applied,
            "skip_reason": skip_reason,
            "reused": reused,
            "call": decision_call.to_dict() if decision_call is not None else None,
        }
        self.last_inherit = inherit
        return ConfigOutput(extract_sql(text), text, calls, {**details, "inherit": inherit})
