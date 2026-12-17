"""Muestra reproducible de diálogos (FR-004, R7)."""

from __future__ import annotations

import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from schema_agent.data.sparc import load_dialogues, sha256_file, split_path
from schema_agent.models import Dialogue, Split
from schema_agent.paths import MUESTRAS


class SampleMismatch(Exception):
    """La huella de la fuente o la selección no coinciden con la muestra guardada."""


@dataclass
class Sample:
    split: Split
    seed: int
    n: int
    source_sha256: str
    dialogues: list[dict]  # {index, db_id, n_turns}
    group: str = ""  # S2 (R6): tuning | confirmation | rescue; vacío en la muestra de S1
    criteria: str = ""
    exclude: str = ""  # S4 (005, R7): nombre de la muestra cuyos diálogos se dejan fuera; vacío si no hay

    def to_dict(self) -> dict:
        out = {
            "split": self.split,
            "seed": self.seed,
            "n": self.n,
            "source_sha256": self.source_sha256,
            "dialogues": self.dialogues,
        }
        if self.group:
            out |= {"group": self.group, "criteria": self.criteria}
        if self.exclude:
            out["exclude"] = self.exclude
        return out


def sample_path(split: Split, seed: int, n: int) -> Path:
    return MUESTRAS / f"{split}_s{seed}_n{n}.json"


def draw_sample(split: Split = "train", n: int = 20, seed: int = 2026, root=None) -> Sample:
    dialogues = load_dialogues(split, root)
    by_db: dict[str, list[Dialogue]] = defaultdict(list)
    for d in dialogues:
        by_db[d.db_id].append(d)
    dbs = sorted(by_db)
    if n > len(dbs):
        raise ValueError(f"n={n} supera el número de bases ({len(dbs)})")
    rng = random.Random(seed)
    rng.shuffle(dbs)
    chosen = [rng.choice(by_db[db]) for db in dbs[:n]]
    return Sample(
        split=split,
        seed=seed,
        n=n,
        source_sha256=sha256_file(split_path(split, root)),
        dialogues=[{"index": d.index, "db_id": d.db_id, "n_turns": d.n_turns} for d in chosen],
    )


def write_sample(sample: Sample, path: Path | None = None) -> Path:
    path = path or sample_path(sample.split, sample.seed, sample.n)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sample.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def read_sample(path: Path | str, root=None) -> Sample:
    """Lee la muestra y falla si la huella de la fuente no coincide."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    s = Sample(**data)
    actual = sha256_file(split_path(s.split, root))
    if actual != s.source_sha256:
        raise SampleMismatch(
            f"la huella de {s.split}.json no coincide con la muestra ({actual[:12]} ≠ {s.source_sha256[:12]})"
        )
    return s


def sample_dialogues(sample: Sample, root=None) -> list[Dialogue]:
    all_d = load_dialogues(sample.split, root)
    return [all_d[d["index"]] for d in sample.dialogues]


def write_or_check(split: Split, n: int, seed: int, root=None) -> tuple[Path, bool]:
    """Escribe la muestra o comprueba que la nueva selección es idéntica a la guardada.

    Devuelve (ruta, creada)."""
    new = draw_sample(split, n, seed, root)
    path = sample_path(split, seed, n)
    if not path.exists():
        return write_sample(new, path), True
    old = read_sample(path, root)
    if old.to_dict() != new.to_dict():
        raise SampleMismatch(f"la selección no coincide con {path}")
    return path, False


def group_sample_path(group: str, seed: int, n: int, exclude: bool = False) -> Path:
    """Muestra de un grupo: `s2_…` (S2/S3) o, si deja fuera otra muestra, `s4_…` (005, R7)."""
    return MUESTRAS / f"{'s4' if exclude else 's2'}_{group}_s{seed}_n{n}.json"


def _excluded(exclude: Path | str | None, root=None) -> tuple[str, set[int]]:
    if exclude is None:
        return "", set()
    path = Path(exclude)
    if not path.is_file():
        raise FileNotFoundError(f"la muestra excluida {path} no existe")
    excluded = read_sample(path, root)
    if excluded.split != "train":
        raise ValueError(f"la muestra excluida {path.name} no es de train")
    return path.name, {d["index"] for d in excluded.dialogues}


def _group_inputs(group: str, seed: int, exclude: Path | str | None, root=None):
    from schema_agent.data.groups import Group, groups_path, read_groups

    gpath = groups_path(seed)
    if not gpath.exists():
        raise FileNotFoundError(f"faltan los grupos {gpath.name}: ejecute antes `arnes groups --seed {seed}`")
    groups = read_groups(gpath, root)
    name, excluded = _excluded(exclude, root)
    dialogues = [d for d in load_dialogues("train", root) if d.index not in excluded]
    return groups, Group(group), dialogues, name


def group_capacity(group: str, seed: int, exclude: Path | str | None = None, root=None) -> int:
    """Diálogos de ≥ 3 turnos del grupo que quedan fuera de la muestra excluida (capacidad restante; R7)."""
    groups, g, dialogues, _ = _group_inputs(group, seed, exclude, root)
    members = set(groups.groups[g])
    return sum(1 for d in dialogues if d.db_id in members and d.n_turns >= 3)


def write_or_check_group(
    group: str, n: int, seed: int, root=None, exclude: Path | str | None = None
) -> tuple[Path, bool]:
    """Muestra de un grupo de bases (R6): la escribe o comprueba que es idéntica. Exige el archivo de grupos. Con
    `exclude` (005, R7), deja fuera los diálogos de esa muestra y la capacidad es la restante.

    Devuelve (ruta, creada)."""
    from schema_agent.data.groups import CRITERIA, draw_group_sample

    groups, g, dialogues, excluded_name = _group_inputs(group, seed, exclude, root)
    chosen = draw_group_sample(groups, dialogues, g, n, seed)
    if any(d.db_id not in groups.groups[g] for d in chosen):
        raise SampleMismatch(f"hay bases fuera del grupo {g}")
    new = Sample(
        split="train",
        seed=seed,
        n=n,
        source_sha256=groups.source_sha256,
        dialogues=[{"index": d.index, "db_id": d.db_id, "n_turns": d.n_turns} for d in chosen],
        group=g.value,
        criteria=CRITERIA,
        exclude=excluded_name,
    )
    path = group_sample_path(g.value, seed, n, exclude=bool(excluded_name))
    if not path.exists():
        return write_sample(new, path), True
    if read_sample(path, root).to_dict() != new.to_dict():
        raise SampleMismatch(f"la selección no coincide con {path}")
    return path, False
