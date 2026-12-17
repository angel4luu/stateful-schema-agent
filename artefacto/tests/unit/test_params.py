"""StateParams: parámetros del ajuste en config/estado.toml, con huella y validación (T002; R4, R5, R9, R14)."""

from __future__ import annotations

import dataclasses
import hashlib
from pathlib import Path

import pytest

from schema_agent.paths import ARTEFACTO
from schema_agent.state.params import DEFAULT_PARAMS_PATH, StateParams
from schema_agent.state.types import Fallback, ItemKind, ParseStatus, Role, TableOrigin

R4_INSTRUCTION = "Reuse them when the current question refers back to earlier results; drop them otherwise."

VALID = """\
theta = 2
render_variant = "lists_v0"
instruction = "Reuse them when the current question refers back to earlier results; drop them otherwise."
fields = ["tables", "columns", "values", "joins"]
neighbour_depth = 1
candidates_k = 3
fallback = "full_schema"
"""


def write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "estado.toml"
    p.write_text(text, encoding="utf-8")
    return p


class TestEnums:
    def test_values_match_data_model(self) -> None:
        assert [r.value for r in Role] == ["select", "filter", "group", "order"]
        assert [k.value for k in ItemKind] == ["table", "column", "value", "join"]
        assert [s.value for s in ParseStatus] == ["ok", "unparseable", "empty"]
        assert [o.value for o in TableOrigin] == ["state", "neighbour", "candidate", "fallback"]
        assert [f.value for f in Fallback] == ["full_schema", "candidate_neighbours"]

    def test_strenum_compares_with_str(self) -> None:
        assert Role.FILTER == "filter"
        assert Fallback("candidate_neighbours") is Fallback.CANDIDATE_NEIGHBOURS


class TestStateParams:
    def test_repository_file_is_valid(self) -> None:
        """El archivo del repositorio cambia en las iteraciones de ajuste (research.md, «Registro de ajuste»); aquí solo
        se exige que sea válido y que conserve la estructura de la iteración 0."""
        assert DEFAULT_PARAMS_PATH == ARTEFACTO / "config" / "estado.toml"
        p = StateParams.load(DEFAULT_PARAMS_PATH)
        assert p.render_variant == "lists_v0"
        assert p.instruction.strip()
        assert set(p.fields) <= {"tables", "columns", "values", "joins"}

    def test_sha256_is_hash_of_file_bytes(self, tmp_path: Path) -> None:
        path = write(tmp_path, VALID)
        assert StateParams.load(path).sha256 == hashlib.sha256(path.read_bytes()).hexdigest()

    def test_sha256_changes_with_file(self, tmp_path: Path) -> None:
        a = StateParams.load(write(tmp_path, VALID)).sha256
        b = StateParams.load(write(tmp_path, VALID + "# comentario\n")).sha256
        assert a != b

    def test_immutable_value_object(self, tmp_path: Path) -> None:
        p = StateParams.load(write(tmp_path, VALID))
        with pytest.raises(dataclasses.FrozenInstanceError):
            p.theta = 3  # type: ignore[misc]
        assert not hasattr(p, "__dict__")  # slots
        assert p == StateParams.load(write(tmp_path, VALID))

    @pytest.mark.parametrize("theta", [1, 2, 3])
    def test_theta_allowed(self, tmp_path: Path, theta: int) -> None:
        assert StateParams.load(write(tmp_path, VALID.replace("theta = 2", f"theta = {theta}"))).theta == theta

    @pytest.mark.parametrize(
        ("old", "new"),
        [
            ("theta = 2", "theta = 0"),
            ("theta = 2", "theta = 4"),
            ("neighbour_depth = 1", "neighbour_depth = 3"),
            ("candidates_k = 3", "candidates_k = 4"),
            ('fallback = "full_schema"', 'fallback = "nothing"'),
            ('fields = ["tables", "columns", "values", "joins"]', 'fields = ["tables", "colours"]'),
            ('fields = ["tables", "columns", "values", "joins"]', "fields = []"),
            (f'instruction = "{R4_INSTRUCTION}"', 'instruction = "  "'),
        ],
    )
    def test_invalid_values_rejected(self, tmp_path: Path, old: str, new: str) -> None:
        text = VALID.replace(old, new)
        assert text != VALID
        with pytest.raises(ValueError):
            StateParams.load(write(tmp_path, text))

    def test_missing_or_unknown_key_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="candidates_k"):
            StateParams.load(write(tmp_path, VALID.replace("candidates_k = 3\n", "")))
        with pytest.raises(ValueError, match="gamma"):
            StateParams.load(write(tmp_path, VALID + "gamma = 1\n"))

    def test_direct_construction_is_validated(self, tmp_path: Path) -> None:
        p = StateParams.load(write(tmp_path, VALID))
        with pytest.raises(ValueError):
            dataclasses.replace(p, theta=5)
        with pytest.raises(ValueError):
            dataclasses.replace(p, fields=())

    def test_bool_is_not_an_int(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):
            StateParams.load(write(tmp_path, VALID.replace("theta = 2", "theta = true")))

    def test_to_dict_is_serialisable(self, tmp_path: Path) -> None:
        d = StateParams.load(write(tmp_path, VALID)).to_dict()
        assert d["fallback"] == "full_schema"
        assert d["fields"] == ["tables", "columns", "values", "joins"]
        assert len(d["sha256"]) == 64
