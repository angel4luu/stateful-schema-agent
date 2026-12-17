"""Análisis posterior de turnos perdidos y ganados entre A-min y A-min-estado (005, tras la compuerta; sin veredicto).

Empareja los turnos t ≥ 2 de dos ejecuciones sobre la misma muestra y los clasifica por EX (ambos bien, ambos mal,
perdido = A-min acierta y A-min-estado no, ganado = al revés), separando los turnos cuyo subesquema de A-min-estado
contiene todas las tablas necesarias de los que no (G1(b) por turno). Describe además los turnos perdidos: error de
ejecución, motivo final del paso agéntico, uso del respaldo de esquema completo y origen de las tablas ausentes. Es
un análisis posterior a la compuerta y se etiqueta como tal: no cambia su veredicto.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from schema_agent.models import TurnRecord

Key = tuple[int, int]  # (diálogo, turno)

CELLS = ("ambos_bien", "perdido", "ganado", "ambos_mal")


def error_kind(r: TurnRecord) -> str:
    """Clase del error de ejecución del SQL final: ok, no_such_table, no_such_column, ambiguous u other."""
    if r.execution.ok:
        return "ok"
    e = (r.execution.error or "").lower()
    if r.execution.timed_out:
        return "timeout"
    for k in ("no such table", "no such column", "ambiguous"):
        if k in e:
            return k.replace(" ", "_")
    return "other"


def _cell(a: int, b: int) -> str:
    return {(1, 1): "ambos_bien", (1, 0): "perdido", (0, 1): "ganado", (0, 0): "ambos_mal"}[(int(a), int(b))]


def _pct(n: int, d: int) -> float:
    return round(100.0 * n / d, 4) if d else 0.0


@dataclass(frozen=True, slots=True)
class Stratum:
    turns: int
    cells: Mapping[str, int]

    @property
    def ex_a_pct(self) -> float:
        return _pct(self.cells["ambos_bien"] + self.cells["perdido"], self.turns)

    @property
    def ex_b_pct(self) -> float:
        return _pct(self.cells["ambos_bien"] + self.cells["ganado"], self.turns)

    @property
    def net(self) -> int:
        return self.cells["ganado"] - self.cells["perdido"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "turns": self.turns,
            "cells": dict(self.cells),
            "ex_a_pct": self.ex_a_pct,
            "ex_b_pct": self.ex_b_pct,
            "net": self.net,
            "diff_pp": round(self.ex_b_pct - self.ex_a_pct, 4),
        }


@dataclass(frozen=True, slots=True)
class LossReport:
    runs: Mapping[str, str]
    all_turns: Stratum
    complete: Stratum
    incomplete: Stratum
    lost: Mapping[str, Mapping[str, int]]
    errors: Mapping[str, Mapping[str, int]]
    missing_origin: Mapping[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "posthoc": True,
            "runs": dict(self.runs),
            "t2": {
                "all": self.all_turns.to_dict(),
                "subschema_complete": self.complete.to_dict(),
                "subschema_incomplete": self.incomplete.to_dict(),
            },
            "lost": {k: dict(v) for k, v in self.lost.items()},
            "exec_errors_all_turns": {k: dict(v) for k, v in self.errors.items()},
            "missing_tables_origin": dict(self.missing_origin),
        }


class LossAnalysis:
    def __init__(
        self,
        incomplete: Mapping[Key, Sequence[str]],
        earlier_tables: Callable[[Key], set[str]],
    ) -> None:
        """`incomplete`: turnos t ≥ 2 de A-min-estado con tablas necesarias fuera del subesquema → esas tablas;
        `earlier_tables(key)`: tablas de las referencias de los turnos anteriores del mismo diálogo."""
        self._incomplete = incomplete
        self._earlier = earlier_tables

    @staticmethod
    def _stratum(pairs: Sequence[tuple[TurnRecord, TurnRecord]]) -> Stratum:
        c = Counter({k: 0 for k in CELLS})
        c.update(_cell(a.ex, b.ex) for a, b in pairs)
        return Stratum(len(pairs), dict(c))

    def analyze(self, a: Sequence[TurnRecord], b: Sequence[TurnRecord]) -> LossReport:
        ka = {(r.dialogue_index, r.turn): r for r in a}
        kb = {(r.dialogue_index, r.turn): r for r in b}
        if ka.keys() != kb.keys():
            raise ValueError("las dos ejecuciones no tienen los mismos turnos")
        if not a or not b:
            raise ValueError("ejecuciones vacías")
        keys = sorted(k for k in ka if k[1] >= 2)
        pairs = [(ka[k], kb[k]) for k in keys]
        inc = [(ka[k], kb[k]) for k in keys if k in self._incomplete]
        com = [(ka[k], kb[k]) for k in keys if k not in self._incomplete]
        lost = [k for k in keys if _cell(ka[k].ex, kb[k].ex) == "perdido"]

        def details(r: TurnRecord) -> Mapping[str, Any]:
            return r.output.details or {}

        origin: Counter[str] = Counter()
        for k, tables in self._incomplete.items():
            earlier = self._earlier(k)
            origin.update("earlier_reference" if t in earlier else "new_in_turn" for t in tables)
        return LossReport(
            runs={"A": a[0].run_id, "B": b[0].run_id},
            all_turns=self._stratum(pairs),
            complete=self._stratum(com),
            incomplete=self._stratum(inc),
            lost={
                "turns": {"total": len(lost), "subschema_incomplete": sum(k in self._incomplete for k in lost)},
                "error_b": dict(Counter(error_kind(kb[k]) for k in lost)),
                "error_b_subschema_incomplete": dict(Counter(error_kind(kb[k]) for k in lost if k in self._incomplete)),
                "agentic_reason_b": dict(
                    Counter(str((details(kb[k]).get("agentic") or {}).get("reason")) for k in lost)
                ),
                "full_schema_fallback_b": dict(
                    Counter(str((details(kb[k]).get("restricted") or {}).get("full_schema")) for k in lost)
                ),
                "turn": dict(Counter(str(k[1]) for k in lost)),
            },
            errors={"A": dict(Counter(error_kind(r) for r in a)), "B": dict(Counter(error_kind(r) for r in b))},
            missing_origin=dict(origin),
        )


def summary_markdown(d: Mapping[str, Any]) -> str:
    t = d["t2"]
    tr = d.get("token_ratio")
    names = {"all": "Todos", "subschema_complete": "Subesquema completo", "subschema_incomplete": "Falta una tabla"}
    lines = [
        "# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)",
        "",
        f"A `{d['runs']['A']}` · B `{d['runs']['B']}`",
        "",
    ]
    if tr:
        lines += [
            f"Razón de tokens B/A {tr['ratio']:.4f} [IC 95 %: {tr['ratio_low']:.4f}; {tr['ratio_high']:.4f}] · "
            f"ΔEX t ≥ 2 {tr['ex']['diff_pp']:+.2f} pp [{tr['ex']['low_pp']:+.2f}; {tr['ex']['high_pp']:+.2f}]",
            "",
        ]
    lines += [
        "| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |",
        "|---|---|---|---|---|---|",
    ]
    for k in ("subschema_complete", "subschema_incomplete", "all"):
        s = t[k]
        lines.append(
            f"| {names[k]} | {s['turns']} | {s['ex_a_pct']:.1f} % | {s['ex_b_pct']:.1f} % | "
            f"{s['cells']['perdido']} / {s['cells']['ganado']} | {s['net']:+d} |"
        )
    lo = d["lost"]
    lines += [
        "",
        f"Perdidos: {lo['turns']['total']} ({lo['turns']['subschema_incomplete']} con tabla ausente); error de B "
        f"{lo['error_b']}; con tabla ausente {lo['error_b_subschema_incomplete']}; "
        f"motivo final {lo['agentic_reason_b']}; respaldo de esquema completo {lo['full_schema_fallback_b']}.",
        f"Errores de ejecución (todos los turnos): A {d['exec_errors_all_turns']['A']}; "
        f"B {d['exec_errors_all_turns']['B']}.",
        f"Origen de las tablas ausentes: {d['missing_tables_origin']}.",
        "",
    ]
    return "\n".join(lines)
