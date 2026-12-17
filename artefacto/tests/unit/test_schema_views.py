"""Vistas del esquema (T012; R4, R5, FR-003, FR-004, caso de aceptación 4 de US1)."""

from __future__ import annotations

import pytest

from schema_agent.context.views import (
    ACTIVE_MARK,
    ActiveFirstSchemaView,
    FullSchemaView,
    RestrictedSchema,
    RestrictedSchemaView,
)
from schema_agent.data.schema import DbSchema
from schema_agent.state.types import Fallback, TableOrigin

from ._schemas import make_schema

SCHEMA = make_schema()


class FixedCandidates:
    """Doble de CandidateSource: devuelve una lista fija, recortada a k."""

    def __init__(self, tables: list[str]) -> None:
        self.tables = tables

    def candidates(self, question: str, schema: DbSchema, k: int) -> list[tuple[str, int]]:
        return [(t, 1) for t in self.tables[:k]]


def restricted(cands: list[str], depth: int = 1, k: int = 3, fallback: Fallback = Fallback.FULL_SCHEMA):
    return RestrictedSchemaView(FixedCandidates(cands), depth=depth, k=k, fallback=fallback)


class TestFullAndActiveFirst:
    def test_full_is_s1_ddl(self) -> None:
        ctx = FullSchemaView().build(SCHEMA, frozenset({"singer"}), "q")
        assert ctx.ddl == SCHEMA.ddl
        assert ctx.restricted is None

    def test_active_first_and_marked(self) -> None:
        ctx = ActiveFirstSchemaView().build(SCHEMA, frozenset({"singer_in_concert", "singer"}), "q")
        assert ctx.ddl == SCHEMA.ddl_for(SCHEMA.tables, first=["singer", "singer_in_concert"], mark=ACTIVE_MARK)
        assert ACTIVE_MARK == "-- active in this conversation"
        assert ctx.restricted is None

    def test_active_first_without_state_is_full(self) -> None:
        assert ActiveFirstSchemaView().build(SCHEMA, frozenset(), "q").ddl == SCHEMA.ddl


class TestRestricted:
    def test_acceptance_4_empty_state_gives_full_schema(self) -> None:
        """Turno 1 (o estado vacío): esquema completo."""
        ctx = restricted(["museum"]).build(SCHEMA, frozenset(), "q")
        assert ctx.ddl == SCHEMA.ddl
        assert ctx.restricted is not None
        assert ctx.restricted.full_schema is True
        assert dict(ctx.restricted.tables) == {}

    def test_state_neighbours_candidates_with_precedence(self) -> None:
        # estado: singer; vecinas d = 1: singer_in_concert; candidatas: singer (ya en estado), museum
        ctx = restricted(["singer", "museum", "singer_in_concert"]).build(SCHEMA, frozenset({"singer"}), "q")
        assert ctx.restricted is not None
        assert dict(ctx.restricted.tables) == {
            "singer": TableOrigin.STATE,
            "singer_in_concert": TableOrigin.NEIGHBOUR,
            "museum": TableOrigin.CANDIDATE,
        }
        assert ctx.restricted.full_schema is False
        assert ctx.ddl == SCHEMA.ddl_for(["singer", "singer_in_concert", "museum"], first=["singer"], mark=ACTIVE_MARK)

    def test_depth_two(self) -> None:
        ctx = restricted([], depth=2).build(SCHEMA, frozenset({"singer"}), "q")
        assert ctx.restricted is not None
        assert set(ctx.restricted.tables) == {"singer", "singer_in_concert", "concert"}

    def test_k_limits_candidates(self) -> None:
        ctx = restricted(["museum", "stadium"], k=1).build(SCHEMA, frozenset({"museum"}), "q")
        assert ctx.restricted is not None
        assert "stadium" not in ctx.restricted.tables

    def test_candidate_neighbours_alternative(self) -> None:
        """Alternativa del ajuste de C: se añaden las vecinas de las candidatas (origen `fallback`)."""
        ctx = restricted(["stadium"], fallback=Fallback.CANDIDATE_NEIGHBOURS).build(SCHEMA, frozenset({"museum"}), "q")
        assert ctx.restricted is not None
        assert dict(ctx.restricted.tables) == {
            "museum": TableOrigin.STATE,
            "stadium": TableOrigin.CANDIDATE,
            "concert": TableOrigin.FALLBACK,
        }

    def test_no_candidates_keeps_state_only(self) -> None:
        ctx = restricted([]).build(SCHEMA, frozenset({"museum"}), "q")
        assert ctx.restricted is not None
        assert dict(ctx.restricted.tables) == {"museum": TableOrigin.STATE}

    def test_to_dict_without_ddl(self) -> None:
        ctx = restricted(["museum"]).build(SCHEMA, frozenset({"singer"}), "q")
        assert ctx.restricted is not None
        d = ctx.restricted.to_dict()
        assert d == {
            "tables": {"museum": "candidate", "singer": "state", "singer_in_concert": "neighbour"},
            "full_schema": False,
            "params": {"depth": 1, "k": 3, "fallback": "full_schema"},
        }

    def test_from_dict_round_trip(self) -> None:
        ctx = restricted(["museum"]).build(SCHEMA, frozenset({"singer"}), "q")
        assert ctx.restricted is not None
        assert RestrictedSchema.from_dict(ctx.restricted.to_dict()) == ctx.restricted

    @pytest.mark.parametrize("depth", [0, 3])
    def test_invalid_depth(self, depth: int) -> None:
        with pytest.raises(ValueError):
            restricted([], depth=depth)


def test_context_package_dependencies() -> None:
    """Dependencias en un solo sentido (R14): context/ usa data/ y state/, nunca configs/, gate/ ni el arnés."""
    import ast
    from pathlib import Path

    import schema_agent.context as pkg

    forbidden = ("configs", "gate", "harness", "llm", "ui", "metrics", "runlog", "cli")
    for path in Path(pkg.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("schema_agent."):
                assert node.module.split(".")[1] not in forbidden, (path.name, node.module)
