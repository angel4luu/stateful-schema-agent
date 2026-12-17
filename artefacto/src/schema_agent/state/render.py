"""Representación del estado para el modelo (R4): bloque de texto con cuatro listas fijas.

B1-min y B2-min usan la misma función; solo cambia `with_memory`, que añade el origen y la edad de cada elemento (D1).
"""

from __future__ import annotations

import re
from collections.abc import Callable

from schema_agent.state.params import StateParams
from schema_agent.state.state import SchemaState, StateItem
from schema_agent.state.types import ItemKind, Role

HEADER = "Schema elements used earlier in this conversation:"
VARIANTS = frozenset({"lists_v0"})
NONE = "- (none)"

_TITLES = {"tables": "Tables:", "columns": "Columns:", "values": "Filter values:", "joins": "Joins:"}
_KINDS = {"tables": ItemKind.TABLE, "columns": ItemKind.COLUMN, "values": ItemKind.VALUE, "joins": ItemKind.JOIN}
_ROLE_ORDER = {r: i for i, r in enumerate(Role)}


_NUMBER = re.compile(r"-?\d+(\.\d+)?")


def _is_number(text: str) -> bool:
    """Solo la forma que da `elements._canonical_number` (entero o decimal sin exponente): `Infinity`, `1e5` o ` 12`
    llegan solo como texto y se muestran entre comillas."""
    return _NUMBER.fullmatch(text) is not None


def _literal(text: str) -> str:
    return text if _is_number(text) else "'" + text.replace("'", "''") + "'"


def _label(item: StateItem) -> str:
    key = item.key
    if isinstance(key, str):
        if item.kind is not ItemKind.COLUMN:
            return key
        roles = ", ".join(r.value for r in sorted(item.roles, key=_ROLE_ORDER.__getitem__))
        return f"{key} [{roles}]" if roles else key
    if item.kind is ItemKind.VALUE:
        col, op, lit = key
        return f"{col} {op} {_literal(lit)}"
    return f"{key[0]} = {key[1]}"


def _memory(item: StateItem) -> str:
    unit = "turn" if item.age == 1 else "turns"
    return f" (from turn {item.origin}, unused for {item.age} {unit})"


class StateRenderer:
    """Bloque de estado según `StateParams` (variante, instrucción y campos); vacío si no hay elementos."""

    def __init__(self, params: StateParams) -> None:
        if params.render_variant not in VARIANTS:
            raise ValueError(f"render_variant = {params.render_variant!r} no está en {sorted(VARIANTS)}")
        self._params = params

    def render(self, state: SchemaState, with_memory: bool) -> str:
        if not state.items:
            return ""
        suffix: Callable[[StateItem], str] = _memory if with_memory else (lambda _i: "")
        lines = [HEADER, self._params.instruction]
        for field in self._params.fields:
            items = [i for i in state.items.values() if i.kind is _KINDS[field]]
            items.sort(key=lambda i: (i.age, _label(i)))
            lines.append(_TITLES[field])
            lines.extend([f"- {_label(i)}{suffix(i)}" for i in items] or [NONE])
        return "\n".join(lines)
