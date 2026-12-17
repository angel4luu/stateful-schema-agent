"""Ejecución sin red de los dos brazos del módulo en una base de juguete."""

from pathlib import Path

import pytest

from schema_agent.agentic.config import SqliteExecutor
from schema_agent.configs.base import get_config
from schema_agent.data.schema import get_schema
from schema_agent.harness.estimate import estimate
from schema_agent.harness.runner import new_run, run_dialogues
from schema_agent.llm.client import RawResponse
from schema_agent.llm.fake import FakeClient
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.models import Dialogue
from schema_agent.runlog.store import RunStore
from unit._roots import make_root


class FixedSource:
    def candidates(self, question: str, schema: object, k: int) -> list[tuple[str, int]]:
        return [("album", k)]


class DecidingFake(FakeClient):
    def _call(self, prompt: str) -> RawResponse:
        if "Output one decision line per ID" in prompt:
            import re

            ids = re.findall(r"(?m)^(C\d+): (?:table|condition|having|group|order|select)\b", prompt)
            sql = super().pick(prompt)
            text = "\n".join(f"{item}: keep" for item in ids) + f"\n```sql\n{sql}\n```"
            self.calls += 1
            return RawResponse(text, self.model_version, self.tokens(prompt), self.tokens(text))
        return super()._call(prompt)

    def pick(self, prompt: str) -> str:
        if "Constraints:" in prompt:
            import re

            ids = re.findall(r"(?m)^(C\d+): (?:table|condition|having|group|order|select)\b", prompt)
            return "\n".join(f"{item}: keep" for item in ids)
        return super().pick(prompt)


DIALOGUES = [
    Dialogue(
        split="train",
        index=0,
        db_id="toy_music",
        questions=["Show all album titles.", "Only those of band 1.", "How many are there?"],
        gold_sql=[
            "SELECT title FROM album",
            "SELECT title FROM album WHERE band_id = 1",
            "SELECT count(*) FROM album WHERE band_id = 1",
        ],
    )
]


@pytest.mark.parametrize("name", ["A-min-r1", "A-min-r2", "A-min-estado-col-r1", "A-min-estado-col-r3"])
def test_simulated_run_and_estimate(tmp_path: Path, name: str) -> None:
    root = make_root(tmp_path / "data")
    client = DecidingFake.with_gold(DIALOGUES)
    kwargs = {"client": client, "root": root}
    if "estado" in name:
        kwargs.update(
            source=FixedSource(), executor=SqliteExecutor(root), schema_of=lambda db_id: get_schema(db_id, root)
        )
    config = get_config(name, **kwargs)
    store = RunStore(name, tmp_path / "runs", tmp_path / "res")
    run = new_run(name, config, client, {"path": "toy", "sha256": "toy"}, 1.0)
    run_dialogues(config, DIALOGUES, store, run, OfficialMetrics(root), root, client=client)
    assert store.read_run().state == "completed"
    records = sorted(store.read_turns(), key=lambda row: row.turn)
    assert len(records) == 3
    assert records[0].output.details["inherit"]["skip_reason"] == "first_turn"
    assert len(records[0].output.llm_calls) == 1
    for record in records[1:]:
        info = record.output.details["inherit"]
        assert info["enumeration"]["constraints"]
        assert set(info["decision"]["labels"]) == {item["id"] for item in info["enumeration"]["constraints"]}
        assert info["applied"]
    base = "A-min-estado-col" if "estado" in name else "A-min"
    baseline_kwargs = dict(kwargs)
    baseline_kwargs.pop("executor", None)
    baseline_kwargs.pop("source", None)
    baseline_kwargs.pop("schema_of", None)
    # The state baseline uses the same injected candidates for an offline comparison.
    if "estado" in name:
        baseline_kwargs.update(
            source=FixedSource(), executor=SqliteExecutor(root), schema_of=lambda db_id: get_schema(db_id, root)
        )
    assert (
        estimate(config, client, DIALOGUES, root).upper_usd
        >= estimate(get_config(base, **baseline_kwargs), client, DIALOGUES, root).upper_usd
    )
