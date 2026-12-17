"""Parámetros del ajuste del estado (`config/estado.toml`) como objeto de valor con huella (R9, R14)."""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from schema_agent.paths import ARTEFACTO
from schema_agent.state.types import Fallback

DEFAULT_PARAMS_PATH = ARTEFACTO / "config" / "estado.toml"

THETAS = frozenset({1, 2, 3})
NEIGHBOUR_DEPTHS = frozenset({1, 2})
CANDIDATES_KS = frozenset({2, 3, 5})
FIELDS = ("tables", "columns", "values", "joins")


def _int_in(data: dict[str, Any], key: str, allowed: frozenset[int]) -> int:
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or value not in allowed:
        raise ValueError(f"{key} = {value!r} no está en {sorted(allowed)}")
    return value


def _text(data: dict[str, Any], key: str) -> str:
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} debe ser un texto no vacío")
    return value


def _fields(data: dict[str, Any]) -> tuple[str, ...]:
    value = data["fields"]
    if not isinstance(value, list) or not value or any(f not in FIELDS for f in value) or len(set(value)) != len(value):
        raise ValueError(f"fields = {value!r}: lista no vacía y sin repetir de {list(FIELDS)}")
    return tuple(value)


@dataclass(frozen=True, slots=True)
class StateParams:
    """θ, representación, instrucción, campos, d, K y respaldo; `sha256` es la huella del archivo leído."""

    theta: int
    render_variant: str
    instruction: str
    fields: tuple[str, ...]
    neighbour_depth: int
    candidates_k: int
    fallback: Fallback
    sha256: str

    def __post_init__(self) -> None:
        checks = {"theta": THETAS, "neighbour_depth": NEIGHBOUR_DEPTHS, "candidates_k": CANDIDATES_KS}
        for key, allowed in checks.items():
            _int_in({key: getattr(self, key)}, key, allowed)
        _text({"render_variant": self.render_variant}, "render_variant")
        _text({"instruction": self.instruction}, "instruction")
        _fields({"fields": list(self.fields)})
        if not isinstance(self.fallback, Fallback):
            raise ValueError(f"fallback = {self.fallback!r} debe ser un Fallback")

    @classmethod
    def load(cls, path: Path = DEFAULT_PARAMS_PATH) -> StateParams:
        raw = path.read_bytes()
        data = tomllib.loads(raw.decode("utf-8"))
        expected = {"theta", "render_variant", "instruction", "fields", "neighbour_depth", "candidates_k", "fallback"}
        if missing := expected - data.keys():
            raise ValueError(f"{path.name}: faltan {sorted(missing)}")
        if unknown := data.keys() - expected:
            raise ValueError(f"{path.name}: claves desconocidas {sorted(unknown)}")
        try:
            fallback = Fallback(data["fallback"])
        except ValueError as e:
            raise ValueError(f"fallback = {data['fallback']!r} no está en {[f.value for f in Fallback]}") from e
        return cls(
            theta=_int_in(data, "theta", THETAS),
            render_variant=_text(data, "render_variant"),
            instruction=_text(data, "instruction"),
            fields=_fields(data),
            neighbour_depth=_int_in(data, "neighbour_depth", NEIGHBOUR_DEPTHS),
            candidates_k=_int_in(data, "candidates_k", CANDIDATES_KS),
            fallback=fallback,
            sha256=hashlib.sha256(raw).hexdigest(),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "theta": self.theta,
            "render_variant": self.render_variant,
            "instruction": self.instruction,
            "fields": list(self.fields),
            "neighbour_depth": self.neighbour_depth,
            "candidates_k": self.candidates_k,
            "fallback": self.fallback.value,
            "sha256": self.sha256,
        }
