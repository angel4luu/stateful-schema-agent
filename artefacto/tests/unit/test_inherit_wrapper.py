"""Envoltorio, caché y registro por turno (006, R1/R6)."""

from dataclasses import dataclass, field

from schema_agent.configs.a0 import ConfigA0
from schema_agent.inherit.constraints import ConstraintEnumerator
from schema_agent.inherit.types import InheritVariant
from schema_agent.inherit.wrapper import InheritWrapper
from schema_agent.llm.client import RawResponse
from schema_agent.llm.fake import FakeClient
from schema_agent.models import TurnInput
from schema_agent.state.elements import SqlElementExtractor
from unit._schemas import make_schema


@dataclass
class Scripted(FakeClient):
    script: list[str] = field(default_factory=list)
    prompts: list[str] = field(default_factory=list)

    def _call(self, prompt: str) -> RawResponse:
        self.prompts.append(prompt)
        text = self.script.pop(0)
        self.calls += 1
        return RawResponse(text, "simulado-1", self.tokens(prompt), self.tokens(text))


def make_ti(turn: int = 2, ddl: str = "DDL") -> TurnInput:
    return TurnInput(turn, ["old"] * (turn - 1), ["SELECT name FROM singer"] * (turn - 1), "new", ddl, "concert_toy")


def make_wrapper(client: Scripted, variant: InheritVariant) -> InheritWrapper:
    return InheritWrapper(
        ConfigA0(client), client, variant, lambda _: ConstraintEnumerator(SqlElementExtractor(make_schema()))
    )


def test_first_turn_unchanged() -> None:
    client = Scripted(model="simulado", script=["```sql\nSELECT 1\n```"])
    wrapper = make_wrapper(client, InheritVariant.V1)
    ti = make_ti(1)
    assert wrapper.build_prompt(ti) == wrapper.inner.build_prompt(ti)
    out = wrapper.answer(ti)
    assert len(out.llm_calls) == 1 and out.details["inherit"]["skip_reason"] == "first_turn"


def test_v1_v3_calls_cache_and_reset() -> None:
    for variant in (InheritVariant.V1, InheritVariant.V3):
        client = Scripted(
            model="simulado",
            script=[
                "C1: keep\nC2: keep",
                "```sql\nSELECT name FROM singer\n```",
                "```sql\nSELECT name FROM singer\n```",
                "C1: keep\nC2: keep",
                "```sql\nSELECT name FROM singer\n```",
            ],
        )
        wrapper = make_wrapper(client, variant)
        first = wrapper.answer(make_ti())
        info = first.details["inherit"]
        assert len(first.llm_calls) == 2 and info["applied"] and not info["reused"]
        assert set(info) == {"variant", "enumeration", "decision", "applied", "skip_reason", "reused", "call"}
        assert info["decision"]["valid"] and info["call"]["model"] == "simulado"
        again = wrapper.answer(make_ti(ddl="OTHER DDL"))
        assert len(again.llm_calls) == 1 and again.details["inherit"]["reused"]
        wrapper.start_dialogue("concert_toy")
        assert len(wrapper.answer(make_ti()).llm_calls) == 2


def test_invalid_decision_and_v2_single_call() -> None:
    bad = Scripted(model="simulado", script=["bad", "```sql\nSELECT 1\n```"])
    w1 = make_wrapper(bad, InheritVariant.V1)
    result = w1.answer(make_ti())
    assert bad.prompts[-1] == w1.inner.build_prompt(make_ti())
    assert result.details["inherit"]["skip_reason"] == "invalid_decision"
    v2 = Scripted(model="simulado", script=["C1: keep\nC2: keep\n```sql\nSELECT name FROM singer\n```"])
    result = make_wrapper(v2, InheritVariant.V2).answer(make_ti())
    assert len(result.llm_calls) == 1 and result.details["inherit"]["decision"]["valid"]
    invalid = Scripted(model="simulado", script=["```sql\nSELECT 1\n```"])
    result = make_wrapper(invalid, InheritVariant.V2).answer(make_ti())
    assert result.sql == "SELECT 1" and result.details["inherit"]["applied"]
    assert not result.details["inherit"]["decision"]["valid"]


def test_estimate_never_calls_model() -> None:
    client = Scripted(model="simulado")
    wrapper = make_wrapper(client, InheritVariant.V1)
    prompt = wrapper.build_prompt(make_ti())
    assert "change" in prompt and not client.prompts
