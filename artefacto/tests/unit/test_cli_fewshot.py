"""The bank CLI plans work without contacting a provider in tests."""

import json
from pathlib import Path

import pytest

from schema_agent.cli import build_parser, cmd_fewshot_bank
from schema_agent.fewshot.bank import ExampleBank
from schema_agent.fewshot.retrieval import TASK
from schema_agent.fewshot.types import BankItem
from schema_agent.models import Dialogue
from schema_agent.posthoc.embeddings import CachedEmbedder
from unit._embedders import FixedEmbedder


def test_fewshot_bank_parser() -> None:
    args = build_parser().parse_args(["fewshot-bank", "--sample", "toy.json", "--budget-usd", "0", "--yes"])
    assert args.sample == ["toy.json"]
    assert args.budget_usd == 0
    assert args.yes


def test_bank_cli_fixed_and_cached_without_provider(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import schema_agent.data.sparc as sparc_module
    import schema_agent.fewshot.bank as bank_module
    import schema_agent.paths as paths_module
    import schema_agent.posthoc.embeddings as embeddings_module

    sample = tmp_path / "sample.json"
    sample.write_text(json.dumps({"dialogues": [{"index": 0, "db_id": "db", "n_turns": 1}]}))
    bank = ExampleBank([BankItem(1, 1, "other", "example", "SELECT 1")])
    excluded: list[list[Path]] = []

    def fake_load(cls: type[ExampleBank], samples: list[Path]) -> ExampleBank:
        excluded.append(list(samples))
        return bank

    monkeypatch.setattr(bank_module.ExampleBank, "load", classmethod(fake_load))
    monkeypatch.setattr(
        sparc_module,
        "load_dialogues",
        lambda split, root=None: [Dialogue("train", 0, "db", ["ask"], ["SELECT 2"])],
    )
    monkeypatch.setattr(paths_module, "RUNS", tmp_path)
    zero_args = build_parser().parse_args(["fewshot-bank", "--sample", str(sample), "--budget-usd", "0", "--yes"])
    blocked = FixedEmbedder({"example": [1, 0], "ask": [0, 1]})
    assert cmd_fewshot_bank(zero_args, embedder=blocked) == 2
    assert blocked.requested == []
    args = build_parser().parse_args(["fewshot-bank", "--sample", str(sample), "--budget-usd", "1", "--yes"])
    fixed = FixedEmbedder({"example": [1, 0], "ask": [0, 1]})
    assert cmd_fewshot_bank(args, embedder=fixed) == 0
    assert {text for _, text in fixed.requested} == {"example", "ask"}
    cache = tmp_path / "cache" / "ejemplos.jsonl"
    cache.parent.mkdir()
    cache.write_text(
        "\n".join(json.dumps({"key": CachedEmbedder._key(t, TASK), "v": [1.0, 0.0]}) for t in ("example", "ask"))
    )

    def forbidden() -> None:
        raise AssertionError("provider must not be called")

    monkeypatch.setattr(embeddings_module, "gemini_call", forbidden)
    assert cmd_fewshot_bank(args) == 0
    # Reviewer fix (2026-12-09): --sample only adds questions; the bank always excludes the tuning sample (R1).
    assert excluded and all(samples == [bank_module.TUNING_SAMPLE] for samples in excluded)
