"""T032 (005, FR-013; R7): `arnes sample --group confirmation --exclude <muestra>` deja fuera los diálogos de la muestra
excluida, solo toma bases del grupo de confirmación, es determinista y falla si `n` supera la capacidad restante."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schema_agent import cli
from schema_agent.data import groups as groups_mod
from schema_agent.data import sample as sample_mod
from schema_agent.data.groups import Group, read_groups


@pytest.fixture
def muestras(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sparc_root: Path) -> Path:
    d = tmp_path / "resultados" / "muestras"
    monkeypatch.setattr(groups_mod, "MUESTRAS", d)
    monkeypatch.setattr(sample_mod, "MUESTRAS", d)
    assert cli.main(["groups", "--seed", "2026"]) == 0
    assert cli.main(["sample", "--group", "confirmation", "--n", "30", "--seed", "2026"]) == 0
    return d


def indices(path: Path) -> set[int]:
    return {d["index"] for d in json.loads(path.read_text(encoding="utf-8"))["dialogues"]}


def test_excluded_dialogues_left_out(muestras: Path, sparc_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    excluded = muestras / "s2_confirmation_s2026_n30.json"
    args = ["sample", "--group", "confirmation", "--exclude", str(excluded), "--n", "40", "--seed", "2026"]
    assert cli.main(args) == 0
    assert "escrita" in capsys.readouterr().out
    path = muestras / "s4_confirmation_s2026_n40.json"
    assert len(indices(path)) == 40
    assert not indices(path) & indices(excluded)
    s = sample_mod.read_sample(path, sparc_root)
    g = read_groups(muestras / "s2_grupos_s2026.json", sparc_root)
    assert {d["db_id"] for d in s.dialogues} <= set(g.groups[Group.CONFIRMATION])  # ni rescate ni ajuste
    assert all(d["n_turns"] >= 3 for d in s.dialogues)
    assert s.group == "confirmation" and s.exclude == excluded.name
    assert cli.main(args) == 0  # determinista: la segunda vez comprueba
    assert "idéntica" in capsys.readouterr().out


def test_remaining_capacity(muestras: Path, sparc_root: Path) -> None:
    excluded = muestras / "s2_confirmation_s2026_n30.json"
    g = read_groups(muestras / "s2_grupos_s2026.json", sparc_root)
    cap = g.capacity[Group.CONFIRMATION]
    remaining = sample_mod.group_capacity(Group.CONFIRMATION, 2026, excluded, sparc_root)
    assert remaining == cap["n4plus"] + cap["n3"] - 30
    assert sample_mod.group_capacity(Group.CONFIRMATION, 2026, None, sparc_root) == cap["n4plus"] + cap["n3"]


def test_over_remaining_capacity_fails(muestras: Path, sparc_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    excluded = muestras / "s2_confirmation_s2026_n30.json"
    remaining = sample_mod.group_capacity(Group.CONFIRMATION, 2026, excluded, sparc_root)
    args = ["sample", "--group", "confirmation", "--exclude", str(excluded), "--n", str(remaining + 1)]
    assert cli.main(args) == 2
    assert "capacidad" in capsys.readouterr().err


def test_exclude_needs_group_and_existing_sample(muestras: Path, capsys: pytest.CaptureFixture[str]) -> None:
    excluded = muestras / "s2_confirmation_s2026_n30.json"
    assert cli.main(["sample", "--split", "train", "--exclude", str(excluded), "--n", "5"]) == 2
    assert "--group" in capsys.readouterr().err
    assert cli.main(["sample", "--group", "confirmation", "--exclude", str(muestras / "no.json"), "--n", "5"]) == 2
    assert "no existe" in capsys.readouterr().err
