"""Comparación pareada de dos ejecuciones sobre los mismos turnos: sin estado y con estado del esquema.

Todo sale de registros ya guardados: los totales, de `turns.jsonl`; el veredicto y los intervalos, del informe de la
compuerta. Aquí no se calcula ningún intervalo ni se llama al modelo; solo se ejecuta, en la base local, el SQL de
referencia de la conversación mostrada, para enseñar la respuesta esperada.
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from schema_agent.data.sparc import db_path
from schema_agent.harness.sql_exec import execute
from schema_agent.models import TURN_GROUPS, Execution, TurnRecord
from schema_agent.paths import ARTEFACTO
from schema_agent.runlog.store import RunStore
from schema_agent.scale.ratio import turn_input_tokens
from schema_agent.state.params import StateParams
from schema_agent.ui.views import RunView, run_view, turn_context


class ComparisonUnavailable(Exception):
    """Falta alguno de los registros de la comparación (p. ej., `runs/` no se versiona)."""


@dataclass(frozen=True, slots=True)
class Side:
    """Totales de una ejecución en un conjunto de turnos."""

    turns: int
    tokens: int
    usd: float
    ex: int

    @property
    def tokens_per_turn(self) -> float:
        return self.tokens / self.turns if self.turns else 0.0

    @property
    def usd_per_1000(self) -> float:
        return 1000 * self.usd / self.turns if self.turns else 0.0

    @property
    def ex_pct(self) -> float:
        return 100 * self.ex / self.turns if self.turns else 0.0


def side(records: list[TurnRecord]) -> Side:
    return Side(
        len(records),
        sum(turn_input_tokens(r) for r in records),
        sum(r.output.totals()["usd"] for r in records),
        sum(r.ex for r in records),
    )


def change_pct(a: float, b: float) -> float:
    """Cambio de `b` respecto de `a`, en % (negativo: `b` gasta menos)."""
    return 100 * (b / a - 1) if a else 0.0


@dataclass
class Comparison:
    a: RunView  # sin estado
    b: RunView  # con estado
    gate: dict[str, Any]
    params: StateParams
    example: int

    def sides(self, keep=lambda r: True) -> tuple[Side, Side]:
        return side([r for r in self.a.records if keep(r)]), side([r for r in self.b.records if keep(r)])

    def groups(self) -> list[dict[str, Any]]:
        """Tokens de entrada por turno según el número de turno, con el mayor valor para la escala de las barras."""
        out = []
        for g in TURN_GROUPS:
            a, b = self.sides(lambda r, g=g: r.turn_group == g)
            if a.turns:
                change = change_pct(a.tokens, b.tokens)
                out.append({"label": "> 4" if g == ">4" else g, "a": a, "b": b, "change": change})
        top = max((max(x["a"].tokens_per_turn, x["b"].tokens_per_turn) for x in out), default=1)
        for x in out:
            x["wa"], x["wb"] = 100 * x["a"].tokens_per_turn / top, 100 * x["b"].tokens_per_turn / top
        return out

    def dialogues_saved(self) -> tuple[int, int]:
        """Diálogos en que la configuración con estado lee menos *tokens*, y el total."""
        a, b = self.a.by_dialogue(), self.b.by_dialogue()
        less = sum(sum(map(turn_input_tokens, b[i])) < sum(map(turn_input_tokens, a[i])) for i in a)
        return less, len(a)

    def reference(self, r: TurnRecord) -> Execution | None:
        """Resultado del SQL de referencia en la base de la ejecución; None si la base no está en esta copia."""
        root = self.a.run.data.get("root")
        db = db_path(r.db_id, ARTEFACTO / root) if root else None
        return execute(db, r.gold_sql) if db and db.exists() else None

    def conversation(self, index: int) -> list[dict[str, Any]] | None:
        """Turnos del diálogo con lo que hizo cada configuración y los totales acumulados."""
        a, b = self.a.by_dialogue().get(index), self.b.by_dialogue().get(index)
        if not a or not b:
            return None
        top = max(turn_input_tokens(r) for r in a + b)
        turns = []
        for i, (ra, rb) in enumerate(zip(a, b, strict=True), start=1):
            sa, sb = side(a[:i]), side(b[:i])
            turns.append(
                {
                    "n": ra.turn,
                    "question": ra.input.get("question", ""),
                    "gold_sql": ra.gold_sql,
                    "gold": self.reference(ra),
                    "a": turn_side(ra, top),
                    "b": turn_side(rb, top),
                    "change": change_pct(turn_input_tokens(ra), turn_input_tokens(rb)),
                    "total_a": sa,
                    "total_b": sb,
                    "total_tokens": change_pct(sa.tokens, sb.tokens),
                    "total_usd": change_pct(sa.usd, sb.usd),
                }
            )
        return turns


def state_chips(details: dict[str, Any]) -> list[str]:
    """Tablas y valores que recuerda el estado al empezar el turno, en su orden."""
    chips = []
    for item in details.get("state", {}).get("items", []):
        if item["kind"] == "table":
            chips.append(item["key"])
        elif item["kind"] == "value":
            chips.append(" ".join(str(x) for x in item["key"]))
    return chips


def turn_side(r: TurnRecord, top: int) -> dict[str, Any]:
    d = r.output.details
    context = turn_context(d) or {}
    return {
        "rec": r,
        "tokens": turn_input_tokens(r),
        "usd": r.output.totals()["usd"],
        "calls": [  # una barra por llamada: la segunda, si la hay, es la corrección o el respaldo
            {"width": round(100 * c.input_tokens / top, 2), "latency_s": round(c.latency_s, 2)}
            for c in r.output.llm_calls
        ],
        "tables": d.get("schema_size", {}).get("tables"),  # tablas del esquema de la primera llamada
        "chips": state_chips(d),
        "agentic": context.get("agentic"),
    }


@lru_cache(maxsize=4)
def _view(runs: Path, resultados: Path, run_id: str, mtime: float) -> RunView:
    return run_view(RunStore(run_id, runs, resultados), resultados)


def example_for(config_path: Path, run_id: str) -> int | None:
    """Diálogo de ejemplo si la ejecución es una de las dos de la comparación."""
    if not config_path.exists():
        return None
    cfg = tomllib.loads(config_path.read_text(encoding="utf-8"))
    return cfg["ejemplo"] if run_id in (cfg["sin_estado"], cfg["con_estado"]) else None


def load_comparison(config_path: Path, runs: Path, resultados: Path) -> Comparison:
    try:
        cfg = tomllib.loads(config_path.read_text(encoding="utf-8"))
        a, b = (
            _view(runs, resultados, cfg[k], (runs / cfg[k] / "turns.jsonl").stat().st_mtime)
            for k in ("sin_estado", "con_estado")
        )
        gate = json.loads((resultados / cfg["compuerta"]).read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ComparisonUnavailable(Path(e.filename).name) from e
    if not any(p["a"] == cfg["sin_estado"] and p["b"] == cfg["con_estado"] for p in gate["partes"].values()):
        raise ValueError("la compuerta de comparacion.toml no corresponde a ese par de ejecuciones")
    if {(r.dialogue_index, r.turn) for r in a.records} != {(r.dialogue_index, r.turn) for r in b.records}:
        raise ValueError("las ejecuciones de comparacion.toml no tienen los mismos turnos")
    params = StateParams.load(config_path.parent / cfg["parametros"])
    if b.run.params_sha256 != params.sha256:
        raise ValueError("los parámetros de comparacion.toml no son los de la ejecución con estado")
    return Comparison(a, b, gate, params, cfg["ejemplo"])
