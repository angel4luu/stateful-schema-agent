"""Registro de ejecuciones:
runs/<run_id>/run.json y turns.jsonl; resumen versionado en resultados/ (FR-011, FR-015, R5).
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from schema_agent.models import MetricsSummary, Run, TurnRecord
from schema_agent.paths import ARTEFACTO, RESULTADOS, RUNS


def now_iso() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _strip_paths(obj: Any) -> Any:
    """Quita rutas locales: conserva solo el nombre del archivo de cualquier valor que parezca una ruta absoluta."""
    if isinstance(obj, dict):
        return {k: _strip_paths(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strip_paths(v) for v in obj]
    if isinstance(obj, str) and (obj.startswith(("/", "~")) or (len(obj) > 2 and obj[1:3] == ":\\")):
        p = Path(obj)
        try:
            return str(p.relative_to(ARTEFACTO))
        except ValueError:
            return p.name
    return obj


class RunStore:
    def __init__(self, run_id: str, runs_dir: Path = RUNS, resultados_dir: Path = RESULTADOS):
        self.run_id = run_id
        self.dir = runs_dir / run_id
        self.resultados_dir = resultados_dir

    @property
    def run_path(self) -> Path:
        return self.dir / "run.json"

    @property
    def turns_path(self) -> Path:
        return self.dir / "turns.jsonl"

    @property
    def summary_path(self) -> Path:
        return self.resultados_dir / self.run_id / "resumen.json"

    def exists(self) -> bool:
        return self.run_path.exists()

    def write_run(self, run: Run) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        run.updated_at = now_iso()
        atomic_write(self.run_path, json.dumps(run.to_dict(), ensure_ascii=False, indent=2) + "\n")

    def read_run(self) -> Run:
        return Run.from_dict(json.loads(self.run_path.read_text(encoding="utf-8")))

    def _drop_partial_line(self) -> None:
        """Recorta una última línea sin salto final (proceso terminado a mitad de escritura), para que el turno
        siguiente no se pegue a ella."""
        if not self.turns_path.exists():
            return
        with open(self.turns_path, "rb+") as f:
            data = f.read()
            if data and not data.endswith(b"\n"):
                f.truncate(data.rfind(b"\n") + 1)

    def append_turn(self, record: TurnRecord) -> None:
        """Una línea por turno, escrita y sincronizada con fsync al terminar el turno."""
        self.dir.mkdir(parents=True, exist_ok=True)
        self._drop_partial_line()
        with open(self.turns_path, "a", encoding="utf-8") as f:
            f.write(record.to_json() + "\n")
            f.flush()
            os.fsync(f.fileno())

    def read_turns(self) -> list[TurnRecord]:
        if not self.turns_path.exists():
            return []
        out = []
        with open(self.turns_path, encoding="utf-8") as f:
            for line in f:
                if not line.endswith("\n") or not line.strip():
                    continue  # última línea truncada por una interrupción: se descarta, como en count_turns
                out.append(TurnRecord.from_dict(json.loads(line)))
        return out

    def count_turns(self) -> int:
        if not self.turns_path.exists():
            return 0
        with open(self.turns_path, encoding="utf-8") as f:
            return sum(1 for line in f if line.endswith("\n") and line.strip())  # sin la línea truncada

    def write_summary(self, summary: MetricsSummary) -> Path:
        self.summary_path.parent.mkdir(parents=True, exist_ok=True)
        data = summary.to_dict()
        data["run"] = _strip_paths(data["run"])
        atomic_write(self.summary_path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        return self.summary_path

    def read_summary(self) -> MetricsSummary | None:
        if not self.summary_path.exists():
            return None
        return MetricsSummary.from_dict(json.loads(self.summary_path.read_text(encoding="utf-8")))


def list_runs(runs_dir: Path = RUNS) -> list[Run]:
    if not runs_dir.exists():
        return []
    runs = []
    for p in sorted(runs_dir.glob("*/run.json")):
        try:
            runs.append(Run.from_dict(json.loads(p.read_text(encoding="utf-8"))))
        except (json.JSONDecodeError, TypeError, KeyError):
            continue
    return sorted(runs, key=lambda r: r.started_at, reverse=True)
