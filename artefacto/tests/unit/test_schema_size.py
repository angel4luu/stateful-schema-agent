"""T009 (005, FR-007): tamaño del esquema que recibió la generación, en `details["schema_size"]`."""

from schema_agent.harness.runner import schema_size

from ._schemas import make_schema

SCHEMA = make_schema()  # 5 tablas, 15 columnas


def test_full_schema_without_restriction():
    assert schema_size(SCHEMA, {}) == {"tables": 5, "columns": 15}


def test_restricted_subschema():
    details = {"restricted": {"tables": {"singer": "state", "concert": "neighbour"}, "full_schema": False}}
    assert schema_size(SCHEMA, details) == {"tables": 2, "columns": 8}


def test_restricted_fallback_to_full_schema():
    details = {"restricted": {"tables": {}, "full_schema": True}}
    assert schema_size(SCHEMA, details) == {"tables": 5, "columns": 15}
