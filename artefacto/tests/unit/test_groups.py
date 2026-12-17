"""Grupos de bases y muestreo por grupo (T013; R6, FR-010)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schema_agent.data import groups as groups_mod
from schema_agent.data import sample as sample_mod
from schema_agent.data.groups import Group, Groups, build_groups, draw_group_sample, read_groups, write_or_check_groups
from schema_agent.data.sample import SampleMismatch
from schema_agent.models import Dialogue


def synthetic() -> list[Dialogue]:
    """20 bases; cada una con un diálogo de 4 turnos, uno de 3, uno de 2 y uno vacío."""
    out: list[Dialogue] = []
    for b in range(20):
        for turns in (4, 3, 2, 0):
            out.append(Dialogue("train", len(out), f"db{b:02d}", ["q"] * turns, ["SELECT 1"] * turns))
    return out


@pytest.fixture
def groups() -> Groups:
    return build_groups(synthetic(), seed=2026, source_sha256="abc")


class TestBuild:
    def test_disjoint_and_complete(self, groups: Groups) -> None:
        all_dbs = [db for g in Group for db in groups.groups[g]]
        assert len(all_dbs) == len(set(all_dbs)) == 20

    def test_shares_of_four_plus_dialogues(self, groups: Groups) -> None:
        # 20 diálogos de ≥ 4 turnos: ajuste hasta 15 % (3), confirmación hasta 70 % acumulado (14), resto rescate
        assert [len(groups.groups[g]) for g in Group] == [3, 11, 6]
        assert groups.capacity[Group.TUNING] == {"n4plus": 3, "n3": 3}

    def test_empty_dialogues_not_counted(self, groups: Groups) -> None:
        assert sum(c["n4plus"] + c["n3"] for c in groups.capacity.values()) == 40

    def test_reproducible_and_seed_dependent(self, groups: Groups) -> None:
        assert build_groups(synthetic(), 2026, "abc") == groups
        assert build_groups(synthetic(), 7, "abc").groups != groups.groups

    def test_group_of(self, groups: Groups) -> None:
        db = groups.groups[Group.RESCUE][0]
        assert groups.group_of(db) is Group.RESCUE

    def test_serialisation_round_trip(self, groups: Groups) -> None:
        d = json.loads(json.dumps(groups.to_dict()))
        assert Groups.from_dict(d) == groups
        assert d["shares"] == {"tuning": 0.15, "confirmation": 0.55, "rescue": 0.3}


class TestSample:
    def test_rounds_four_plus_first_then_three(self, groups: Groups) -> None:
        chosen = draw_group_sample(groups, synthetic(), Group.TUNING, n=5, seed=2026)
        assert [d.n_turns for d in chosen] == [4, 4, 4, 3, 3]
        assert [d.db_id for d in chosen[:3]] == list(groups.groups[Group.TUNING])
        assert len({d.index for d in chosen}) == 5

    def test_every_db_in_its_group(self, groups: Groups) -> None:
        chosen = draw_group_sample(groups, synthetic(), Group.CONFIRMATION, n=15, seed=2026)
        assert {d.db_id for d in chosen} <= set(groups.groups[Group.CONFIRMATION])

    def test_never_shorter_than_three_turns(self, groups: Groups) -> None:
        chosen = draw_group_sample(groups, synthetic(), Group.TUNING, n=6, seed=2026)
        assert min(d.n_turns for d in chosen) == 3

    def test_over_capacity_rejected(self, groups: Groups) -> None:
        with pytest.raises(ValueError, match="capacidad"):
            draw_group_sample(groups, synthetic(), Group.TUNING, n=7, seed=2026)

    def test_reproducible(self, groups: Groups) -> None:
        a = draw_group_sample(groups, synthetic(), Group.RESCUE, n=8, seed=2026)
        assert a == draw_group_sample(groups, synthetic(), Group.RESCUE, n=8, seed=2026)


class TestFiles:
    @pytest.fixture
    def muestras(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        d = tmp_path / "muestras"
        monkeypatch.setattr(groups_mod, "MUESTRAS", d)
        monkeypatch.setattr(sample_mod, "MUESTRAS", d)
        return d

    def test_groups_file_on_train(self, muestras: Path, sparc_root: Path) -> None:
        path, created = write_or_check_groups(2026, sparc_root)
        assert created and path == muestras / "s2_grupos_s2026.json"
        assert write_or_check_groups(2026, sparc_root) == (path, False)
        g = read_groups(path, sparc_root)
        assert sum(len(v) for v in g.groups.values()) == 140
        four_plus = sum(c["n4plus"] for c in g.capacity.values())
        assert g.capacity[Group.TUNING]["n4plus"] >= 0.15 * four_plus

    def test_wrong_source_hash_fails(self, muestras: Path, sparc_root: Path) -> None:
        path, _ = write_or_check_groups(2026, sparc_root)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["source_sha256"] = "0" * 64
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(SampleMismatch):
            read_groups(path, sparc_root)

    def test_group_sample_file(self, muestras: Path, sparc_root: Path) -> None:
        write_or_check_groups(2026, sparc_root)
        path, created = sample_mod.write_or_check_group(Group.TUNING, 10, 2026, sparc_root)
        assert created and path == muestras / "s2_tuning_s2026_n10.json"
        s = sample_mod.read_sample(path, sparc_root)
        assert s.group == "tuning" and s.criteria == groups_mod.CRITERIA
        assert sample_mod.write_or_check_group(Group.TUNING, 10, 2026, sparc_root) == (path, False)
        g = read_groups(muestras / "s2_grupos_s2026.json", sparc_root)
        assert {d["db_id"] for d in s.dialogues} <= set(g.groups[Group.TUNING])

    def test_s1_sample_unchanged(self, sparc_root: Path) -> None:
        """La muestra de S1 (sin grupo) se sigue leyendo y se serializa igual que su archivo."""
        path = Path(sample_mod.__file__).resolve().parents[3] / "resultados" / "muestras" / "train_s2026_n20.json"
        s = sample_mod.read_sample(path, sparc_root)
        assert s.to_dict() == json.loads(path.read_text(encoding="utf-8"))


def test_cli_groups_and_group_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sparc_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from schema_agent import cli

    d = tmp_path / "resultados" / "muestras"
    monkeypatch.setattr(groups_mod, "MUESTRAS", d)
    monkeypatch.setattr(sample_mod, "MUESTRAS", d)
    assert cli.main(["sample", "--group", "tuning", "--n", "6", "--seed", "2026"]) == 2  # faltan los grupos
    assert "arnes groups" in capsys.readouterr().err
    assert cli.main(["groups", "--seed", "2026"]) == 0
    assert "escritos" in capsys.readouterr().out
    assert cli.main(["groups", "--seed", "2026"]) == 0
    assert "idénticos" in capsys.readouterr().out
    assert cli.main(["sample", "--group", "tuning", "--n", "6", "--seed", "2026"]) == 0
    assert (d / "s2_tuning_s2026_n6.json").is_file()
    assert cli.main(["sample", "--split", "dev", "--group", "tuning", "--n", "6"]) == 2
