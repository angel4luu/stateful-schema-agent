"""Criterio de ajuste y registro de iteraciones (FR-013, R15).

- **Criterio:** EX en los turnos t ≥ 2 de la muestra de ajuste. En la etapa B se mide B2-min; en la C, C-min, y la
  iteración solo es válida si G1(b) (recuerdo de tablas del subesquema registrado) llega al 95 %. Un cambio se conserva
  solo si mejora estrictamente la referencia (la mejor iteración conservada o la línea base); un empate no se conserva.
- **Registro:** `resultados/ajuste/iteraciones.json` con una entrada por iteración. Rechaza identificadores repetidos,
  una cuarta iteración de B, una tercera de C y cualquier iteración (salvo las líneas base «0» y «C0») cuya anotación
  («Iteración <id>» en research.md) no esté versionada en un commit anterior a la primera de sus ejecuciones.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from schema_agent.context.views import RestrictedSchema
from schema_agent.data.schema import DbSchema
from schema_agent.gate.g1 import MechanismCheck, RecallResult
from schema_agent.models import Dialogue, TurnRecord
from schema_agent.paths import RESULTADOS

MIN_TABLE_RECALL_PCT = 95.0
MAX_ITERATIONS = {"B": 3, "C": 2}
ITERATIONS_PATH = RESULTADOS / "ajuste" / "iteraciones.json"
RESEARCH_REL_PATH = "artefacto/specs/003-mvp-estado/research.md"  # relativo a la raíz del repositorio


class TuningError(Exception):
    """Iteración que el protocolo de ajuste no admite."""


class Stage(StrEnum):
    BASELINE = "baseline"
    B = "B"
    C = "C"


class TurnResult(Protocol):
    @property
    def turn(self) -> int: ...
    @property
    def ex(self) -> int: ...


def ex_after_first_turn(records: Iterable[TurnResult]) -> float:
    """EX (%) en los turnos t ≥ 2."""
    later = [r.ex for r in records if r.turn >= 2]
    if not later:
        raise TuningError("no hay turnos t ≥ 2")
    return 100.0 * sum(later) / len(later)


@dataclass(frozen=True, slots=True)
class CriterionValue:
    value: float
    reference: float | None
    valid: bool
    kept: bool
    table_recall_pct: float | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "value": round(self.value, 4),
            "reference": self.reference,
            "valid": self.valid,
            "kept": self.kept,
        }
        if self.table_recall_pct is not None:
            out["table_recall_pct"] = self.table_recall_pct
            out["min_table_recall_pct"] = MIN_TABLE_RECALL_PCT
        return out


class TuningCriterion:
    """`reference=None` = línea base: se mide sin decisión."""

    @staticmethod
    def _decide(value: float, reference: float | None, valid: bool, recall: float | None = None) -> CriterionValue:
        kept = valid and reference is not None and value > reference
        return CriterionValue(value, reference, valid, kept, recall)

    def for_b(self, records: Iterable[TurnResult], reference: float | None) -> CriterionValue:
        return self._decide(ex_after_first_turn(records), reference, valid=True)

    def for_c(self, records: Iterable[TurnResult], reference: float | None, table_recall_pct: float) -> CriterionValue:
        valid = table_recall_pct >= MIN_TABLE_RECALL_PCT
        return self._decide(ex_after_first_turn(records), reference, valid, table_recall_pct)


def table_recall_from_records(records: Sequence[TurnRecord], schema_of: Callable[[str], DbSchema]) -> RecallResult:
    """G1(b): recuerdo de tablas del subesquema que C-min registró en `details` en cada turno."""
    by_dialogue: dict[int, list[TurnRecord]] = defaultdict(list)
    for r in records:
        by_dialogue[r.dialogue_index].append(r)
    pairs: list[tuple[Dialogue, list[RestrictedSchema | None]]] = []
    for index, recs in sorted(by_dialogue.items()):
        recs.sort(key=lambda r: r.turn)
        if [r.turn for r in recs] != list(range(1, len(recs) + 1)):
            raise TuningError(f"el diálogo {index} tiene turnos incompletos")
        if any("restricted" not in r.output.details for r in recs):
            raise TuningError(f"el diálogo {index} no tiene el subesquema («restricted») en details: ¿es de C-min?")
        dialogue = Dialogue("train", index, recs[0].db_id, [""] * len(recs), [r.gold_sql for r in recs])
        pairs.append((dialogue, [RestrictedSchema.from_dict(r.output.details["restricted"]) for r in recs]))
    # θ no interviene en el recuerdo de tablas; se pasa el mínimo válido.
    return MechanismCheck(schema_of, theta=1).table_recall(pairs)


@dataclass(frozen=True, slots=True)
class TuningIteration:
    id: str
    stage: Stage
    annotation_commit: str
    run_ids: tuple[str, ...]
    value: float
    reference: float | None
    valid: bool
    kept: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "stage": self.stage.value,
            "annotation_commit": self.annotation_commit,
            "run_ids": list(self.run_ids),
            "value": self.value,
            "reference": self.reference,
            "valid": self.valid,
            "kept": self.kept,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> TuningIteration:
        ref = data["reference"]
        return cls(
            id=str(data["id"]),
            stage=Stage(data["stage"]),
            annotation_commit=str(data["annotation_commit"]),
            run_ids=tuple(data["run_ids"]),
            value=float(data["value"]),
            reference=None if ref is None else float(ref),
            valid=bool(data["valid"]),
            kept=bool(data["kept"]),
        )


class AnnotationChecker(Protocol):
    def annotated_before(self, commit: str, marker: str, when: str) -> bool: ...


class GitAnnotationChecker:
    """La anotación «Iteración <marker>» está en research.md tal como quedó en `commit`, y ese commit es anterior a
    `when` (inicio de la primera ejecución de la iteración, ISO 8601)."""

    def __init__(self, repo: Path, research_rel_path: str = RESEARCH_REL_PATH) -> None:
        self._repo = repo
        self._path = research_rel_path

    def _git(self, *args: str) -> str | None:
        done = subprocess.run(["git", "-C", str(self._repo), *args], capture_output=True, text=True, check=False)
        return done.stdout if done.returncode == 0 else None

    def annotated_before(self, commit: str, marker: str, when: str) -> bool:
        date = self._git("log", "-1", "--format=%cI", f"{commit}^{{commit}}", "--")
        if not date or datetime.fromisoformat(date.strip()) > datetime.fromisoformat(when):
            return False
        text = self._git("show", f"{commit}:{self._path}")
        return text is not None and re.search(rf"Iteración {re.escape(marker)}(?![\w-])", text) is not None


class IterationLog:
    def __init__(self, path: Path, checker: AnnotationChecker) -> None:
        self._path = path
        self._checker = checker
        self._entries: list[TuningIteration] = []
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            self._entries = [TuningIteration.from_dict(d) for d in data["iterations"]]

    def entries(self) -> tuple[TuningIteration, ...]:
        return tuple(self._entries)

    def add(self, iteration: TuningIteration, when: str) -> None:
        """Valida y añade la iteración; `when` = inicio de su primera ejecución."""
        if any(e.id == iteration.id for e in self._entries):
            raise TuningError(f"la iteración {iteration.id} ya está registrada")
        if iteration.stage is not Stage.BASELINE:
            limit = MAX_ITERATIONS[iteration.stage.value]
            if sum(e.stage is iteration.stage for e in self._entries) >= limit:
                raise TuningError(f"la etapa {iteration.stage.value} admite como máximo {limit} iteraciones")
            if not self._checker.annotated_before(iteration.annotation_commit, iteration.id, when):
                raise TuningError(
                    f"la anotación «Iteración {iteration.id}» no está versionada en {iteration.annotation_commit} "
                    "antes de la primera ejecución"
                )
        self._entries.append(iteration)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"iterations": [e.to_dict() for e in self._entries]}
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._path)
