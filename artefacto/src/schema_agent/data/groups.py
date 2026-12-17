"""Grupos de bases de *train* y muestreo dentro de un grupo (R6; FR-010, FR-014, FR-015).

Las bases se ordenan por nombre y se barajan con la semilla; en ese orden se asignan al grupo de ajuste hasta reunir el
15 % de los diálogos de 4 o más turnos, al de confirmación hasta el 55 % y el resto al de rescate. Los grupos se fijan
antes de ver ningún resultado; el rescate dispone de bases nunca usadas.
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any

from schema_agent.data.sample import SampleMismatch
from schema_agent.data.sparc import load_dialogues, sha256_file, split_path
from schema_agent.models import Dialogue
from schema_agent.paths import MUESTRAS

MIN_TURNS = 3
LONG_TURNS = 4

CRITERIA = (
    "Diálogos de train de las bases del grupo, por rondas sobre las bases en el orden barajado con la semilla: un "
    "diálogo por base y ronda, primero los de 4 o más turnos y después los de 3 (R6)."
)


class Group(StrEnum):
    TUNING = "tuning"
    CONFIRMATION = "confirmation"
    RESCUE = "rescue"


SHARES_PCT: Mapping[Group, int] = MappingProxyType({Group.TUNING: 15, Group.CONFIRMATION: 55, Group.RESCUE: 30})


@dataclass(frozen=True, slots=True)
class Groups:
    """Bases de cada grupo (en el orden barajado) y diálogos disponibles por grupo (`n4plus`, `n3`)."""

    seed: int
    source_sha256: str
    groups: Mapping[Group, tuple[str, ...]]
    capacity: Mapping[Group, Mapping[str, int]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "groups", MappingProxyType({g: tuple(self.groups[g]) for g in Group}))
        object.__setattr__(
            self, "capacity", MappingProxyType({g: MappingProxyType(dict(self.capacity[g])) for g in Group})
        )
        dbs = [db for g in Group for db in self.groups[g]]
        if len(dbs) != len(set(dbs)):
            raise ValueError("los grupos no son disjuntos")

    def group_of(self, db_id: str) -> Group:
        for g in Group:
            if db_id in self.groups[g]:
                return g
        raise KeyError(db_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "source_sha256": self.source_sha256,
            "shares": {g.value: SHARES_PCT[g] / 100 for g in Group},
            "groups": {g.value: list(self.groups[g]) for g in Group},
            "capacity": {g.value: dict(self.capacity[g]) for g in Group},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Groups:
        return cls(
            seed=int(data["seed"]),
            source_sha256=str(data["source_sha256"]),
            groups={Group(g): tuple(dbs) for g, dbs in data["groups"].items()},
            capacity={Group(g): dict(c) for g, c in data["capacity"].items()},
        )


def _by_db(dialogues: Sequence[Dialogue]) -> tuple[dict[str, list[Dialogue]], dict[str, list[Dialogue]], list[str]]:
    """Diálogos de ≥ 4 turnos y de 3 turnos por base, y las bases con algún turno (ordenadas)."""
    long: dict[str, list[Dialogue]] = defaultdict(list)
    three: dict[str, list[Dialogue]] = defaultdict(list)
    dbs = set()
    for d in dialogues:
        if d.n_turns == 0:
            continue
        dbs.add(d.db_id)
        if d.n_turns >= LONG_TURNS:
            long[d.db_id].append(d)
        elif d.n_turns == MIN_TURNS:
            three[d.db_id].append(d)
    return long, three, sorted(dbs)


def build_groups(dialogues: Sequence[Dialogue], seed: int, source_sha256: str) -> Groups:
    long, three, dbs = _by_db(dialogues)
    random.Random(seed).shuffle(dbs)
    total = sum(len(v) for v in long.values())
    members: dict[Group, list[str]] = {g: [] for g in Group}
    reached = dict.fromkeys(Group, 0)
    for db in dbs:
        group = next(
            (g for g in (Group.TUNING, Group.CONFIRMATION) if 100 * reached[g] < SHARES_PCT[g] * total),
            Group.RESCUE,
        )
        members[group].append(db)
        reached[group] += len(long[db])
    capacity = {
        g: {"n4plus": sum(len(long[db]) for db in members[g]), "n3": sum(len(three[db]) for db in members[g])}
        for g in Group
    }
    return Groups(
        seed=seed, source_sha256=source_sha256, groups={g: tuple(v) for g, v in members.items()}, capacity=capacity
    )


def draw_group_sample(groups: Groups, dialogues: Sequence[Dialogue], group: Group, n: int, seed: int) -> list[Dialogue]:
    """Rondas sobre las bases del grupo en su orden: un diálogo por base y ronda; primero ≥ 4 turnos, luego 3."""
    members = groups.groups[group]
    long, three, _ = _by_db([d for d in dialogues if d.db_id in members])
    available = sum(len(long[db]) + len(three[db]) for db in members)
    if n > available:
        raise ValueError(f"n = {n} supera la capacidad del grupo {group} ({available} diálogos de ≥ 3 turnos)")
    rng = random.Random(seed)
    for db in members:
        long[db].sort(key=lambda d: d.index)
        three[db].sort(key=lambda d: d.index)
        rng.shuffle(long[db])
        rng.shuffle(three[db])
    chosen: list[Dialogue] = []
    for lists in (long, three):
        rounds = max((len(lists[db]) for db in members), default=0)
        for r in range(rounds):
            for db in members:
                if r < len(lists[db]):
                    chosen.append(lists[db][r])
                    if len(chosen) == n:
                        return chosen
    return chosen


def groups_path(seed: int) -> Path:
    return MUESTRAS / f"s2_grupos_s{seed}.json"


def read_groups(path: Path, root: Path | str | None = None) -> Groups:
    """Lee los grupos y falla si la huella de `train.json` no coincide."""
    g = Groups.from_dict(json.loads(path.read_text(encoding="utf-8")))
    actual = sha256_file(split_path("train", root))
    if actual != g.source_sha256:
        raise SampleMismatch(
            f"la huella de train.json no coincide con los grupos ({actual[:12]} ≠ {g.source_sha256[:12]})"
        )
    return g


def write_or_check_groups(seed: int, root: Path | str | None = None) -> tuple[Path, bool]:
    """Escribe los grupos o comprueba que coinciden con los guardados. Devuelve (ruta, creados)."""
    new = build_groups(load_dialogues("train", root), seed, sha256_file(split_path("train", root)))
    path = groups_path(seed)
    if path.exists():
        if read_groups(path, root) != new:
            raise SampleMismatch(f"los grupos no coinciden con {path}")
        return path, False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(new.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path, True
