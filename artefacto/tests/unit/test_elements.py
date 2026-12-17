"""SqlElementExtractor.extract (T004; R1–R2, contracts/estado.md)."""

from __future__ import annotations

import json

import pytest

from schema_agent.state.elements import Elements, SqlElementExtractor
from schema_agent.state.types import ParseStatus, Role

from ._schemas import make_schema

S = Role.SELECT
F = Role.FILTER
G = Role.GROUP
O = Role.ORDER  # noqa: E741


@pytest.fixture(scope="module")
def ex() -> SqlElementExtractor:
    return SqlElementExtractor(make_schema())


class TestTablesAndAliases:
    def test_aliases_resolved_to_real_names(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id")
        assert e.parse_status is ParseStatus.OK
        assert e.tables == frozenset({"singer", "singer_in_concert"})
        assert dict(e.columns) == {"singer.name": frozenset({S})}

    def test_identifiers_lowercased(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT Name FROM SINGER WHERE Age > 30")
        assert e.tables == frozenset({"singer"})
        assert set(e.columns) == {"singer.name", "singer.age"}

    def test_subquery_tables_included(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT name FROM singer WHERE singer_id IN (SELECT singer_id FROM singer_in_concert)")
        assert e.tables == frozenset({"singer", "singer_in_concert"})
        assert dict(e.columns) == {
            "singer.name": frozenset({S}),
            "singer.singer_id": frozenset({F}),
            "singer_in_concert.singer_id": frozenset({S}),
        }

    @pytest.mark.parametrize("op", ["UNION", "INTERSECT", "EXCEPT"])
    def test_set_operation_operands(self, ex: SqlElementExtractor, op: str) -> None:
        e = ex.extract(f"SELECT name FROM singer {op} SELECT name FROM stadium")
        assert e.tables == frozenset({"singer", "stadium"})
        assert set(e.columns) == {"singer.name", "stadium.name"}


class TestRoles:
    def test_select_inside_aggregate(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT avg(age), max(capacity) FROM singer JOIN stadium")
        assert dict(e.columns) == {"singer.age": frozenset({S}), "stadium.capacity": frozenset({S})}

    def test_where_and_having_are_filter(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT country FROM singer WHERE age > 20 GROUP BY country HAVING avg(age) > 30")
        assert dict(e.columns) == {"singer.country": frozenset({S, G}), "singer.age": frozenset({F})}

    def test_order(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT name FROM singer ORDER BY age DESC LIMIT 1")
        assert dict(e.columns) == {"singer.name": frozenset({S}), "singer.age": frozenset({O})}

    def test_several_roles_per_column(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT age FROM singer WHERE age > 1 GROUP BY age ORDER BY age")
        assert dict(e.columns) == {"singer.age": frozenset({S, F, G, O})}

    @pytest.mark.parametrize("sql", ["SELECT * FROM singer", "SELECT count(*) FROM singer"])
    def test_star_is_not_a_column(self, ex: SqlElementExtractor, sql: str) -> None:
        e = ex.extract(sql)
        assert e.tables == frozenset({"singer"})
        assert dict(e.columns) == {}

    def test_on_columns_only_as_join(self, ex: SqlElementExtractor) -> None:
        e = ex.extract(
            "SELECT T2.year FROM singer_in_concert AS T1 JOIN concert AS T2 ON T1.concert_id = T2.concert_id"
        )
        assert dict(e.columns) == {"concert.year": frozenset({S})}
        assert e.joins == frozenset({("concert.concert_id", "singer_in_concert.concert_id")})

    def test_on_column_also_used_elsewhere_keeps_that_role(self, ex: SqlElementExtractor) -> None:
        e = ex.extract(
            "SELECT T1.singer_id FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id"
        )
        assert dict(e.columns) == {"singer.singer_id": frozenset({S})}


class TestValues:
    @pytest.mark.parametrize(
        ("predicate", "value"),
        [
            ("age = 30", ("singer.age", "=", "30")),
            ("age != 30", ("singer.age", "!=", "30")),
            ("age <> 30", ("singer.age", "!=", "30")),
            ("age < 30", ("singer.age", "<", "30")),
            ("age > 30", ("singer.age", ">", "30")),
            ("age <= 30", ("singer.age", "<=", "30")),
            ("age >= 30.50", ("singer.age", ">=", "30.5")),
            ("age = 30.0", ("singer.age", "=", "30")),
            ("age > -2", ("singer.age", ">", "-2")),
            ("30 < age", ("singer.age", ">", "30")),
            ("name LIKE '%Joe%'", ("singer.name", "like", "%Joe%")),
            ("country = 'France'", ("singer.country", "=", "France")),
        ],
    )
    def test_comparison_with_literal(
        self, ex: SqlElementExtractor, predicate: str, value: tuple[str, str, str]
    ) -> None:
        e = ex.extract(f"SELECT name FROM singer WHERE {predicate}")
        assert e.values == frozenset({value})

    @pytest.mark.parametrize(
        "predicate",
        [
            "NOT country = 'France'",
            "NOT (country = 'France')",
            "NOT ((country = 'France'))",
            "NOT (country = 'France' AND age IS NULL)",
            "NOT NOT NOT country = 'France'",
        ],
    )
    def test_negation_kept_through_parentheses(self, ex: SqlElementExtractor, predicate: str) -> None:
        """Revisión de T043, hallazgo 3: `NOT (…)` no debe perder la negación."""
        e = ex.extract(f"SELECT name FROM singer WHERE {predicate}")
        assert e.values == frozenset({("singer.country", "not =", "France")})

    def test_double_negation_cancels(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT name FROM singer WHERE NOT (NOT country = 'France')")
        assert e.values == frozenset({("singer.country", "=", "France")})

    def test_in_list_gives_one_value_per_literal(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT name FROM singer WHERE country IN ('France', 'Spain')")
        assert e.values == frozenset({("singer.country", "in", "France"), ("singer.country", "in", "Spain")})

    def test_between_gives_both_bounds(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT name FROM singer WHERE age BETWEEN 20 AND 30")
        assert e.values == frozenset({("singer.age", "between", "20"), ("singer.age", "between", "30")})

    def test_having_value(self, ex: SqlElementExtractor) -> None:
        e = ex.extract("SELECT country FROM singer GROUP BY country HAVING max(age) > 40")
        assert e.values == frozenset()  # el lado izquierdo es un agregado, no una columna

    @pytest.mark.parametrize(
        "sql",
        [
            "SELECT name FROM singer WHERE age > (SELECT avg(age) FROM singer)",
            "SELECT name FROM singer WHERE singer_id IN (SELECT singer_id FROM singer_in_concert)",
            "SELECT T1.name FROM singer AS T1, stadium AS T2 WHERE T1.name = T2.name",
        ],
    )
    def test_no_value_against_subquery_or_column(self, ex: SqlElementExtractor, sql: str) -> None:
        assert ex.extract(sql).values == frozenset()

    def test_values_inside_subquery(self, ex: SqlElementExtractor) -> None:
        e = ex.extract(
            "SELECT name FROM stadium WHERE stadium_id IN (SELECT stadium_id FROM concert WHERE year = 2014)"
        )
        assert e.values == frozenset({("concert.year", "=", "2014")})


class TestJoinsAndQuotes:
    def test_join_pair_is_canonical(self, ex: SqlElementExtractor) -> None:
        a = ex.extract("SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 ON T2.singer_id = T1.singer_id")
        b = ex.extract("SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id")
        assert a.joins == b.joins == frozenset({("singer.singer_id", "singer_in_concert.singer_id")})

    def test_double_quoted_literal_becomes_value(self, ex: SqlElementExtractor) -> None:
        e = ex.extract('SELECT name FROM singer WHERE country = "John\'s land"')
        assert e.parse_status is ParseStatus.OK
        assert e.values == frozenset({("singer.country", "=", "John's land")})

    def test_double_quoted_name_stays_identifier(self, ex: SqlElementExtractor) -> None:
        e = ex.extract('SELECT "Name" FROM "singer" WHERE "age" > 3')
        assert e.tables == frozenset({"singer"})
        assert set(e.columns) == {"singer.name", "singer.age"}
        assert e.values == frozenset({("singer.age", ">", "3")})


class TestStatusAndInvariant:
    @pytest.mark.parametrize("sql", ["", "   ", "\n"])
    def test_empty(self, ex: SqlElementExtractor, sql: str) -> None:
        e = ex.extract(sql)
        assert e.parse_status is ParseStatus.EMPTY
        assert e.tables == frozenset()
        assert e.error is None

    @pytest.mark.parametrize(
        "sql",
        [
            "SELEC name FROM singer",
            "SELECT name FROM singer WHERE age ! = 3",
            "SELECT height FROM singer",  # columna inexistente
            "SELECT name FROM planets",  # tabla inexistente
            # tablas inexistentes con columnas calificadas o sin columnas: qualify no las rechaza (SQL de otra base)
            "SELECT count(*) FROM planets",
            "SELECT count(*) FROM albums AS T1 JOIN artists AS T2 ON T1.artist_id = T2.id WHERE T2.name = 'x'",
            "SELECT count(*) FROM singer AS T1 JOIN planets AS T2 ON T1.singer_id = T2.singer_id",
            "SELECT T1.weight FROM singer AS T1",  # columna calificada inexistente
            "SELECT name FROM singer JOIN stadium",  # columna ambigua
            "SELECT name FROM singer; SELECT name FROM stadium",
        ],
    )
    def test_unparseable_never_raises(self, ex: SqlElementExtractor, sql: str) -> None:
        e = ex.extract(sql)
        assert e.parse_status is ParseStatus.UNPARSEABLE
        assert e.error and "\x1b" not in e.error
        assert e.tables == frozenset() and dict(e.columns) == {} and e.values == frozenset() and e.joins == frozenset()

    @pytest.mark.parametrize(
        "sql",
        [
            "SELECT T1.name, count(*) FROM singer AS T1 JOIN singer_in_concert AS T2 ON T1.singer_id = T2.singer_id "
            "JOIN concert AS T3 ON T2.concert_id = T3.concert_id WHERE T3.year > 2013 GROUP BY T1.name",
            "SELECT name FROM stadium WHERE capacity BETWEEN 5000 AND 10000 EXCEPT SELECT T2.name FROM concert AS T1 "
            "JOIN stadium AS T2 ON T1.stadium_id = T2.stadium_id WHERE T1.year = 2014",
        ],
    )
    def test_every_element_belongs_to_a_table(self, ex: SqlElementExtractor, sql: str) -> None:
        e = ex.extract(sql)
        assert e.parse_status is ParseStatus.OK
        assert {c.split(".")[0] for c in e.columns} <= e.tables
        assert {v[0].split(".")[0] for v in e.values} <= e.tables
        assert {c.split(".")[0] for j in e.joins for c in j} <= e.tables

    def test_value_object_and_stable_serialisation(self, ex: SqlElementExtractor) -> None:
        sql = "SELECT name, age FROM singer WHERE country IN ('Spain', 'France') ORDER BY age"
        a, b = ex.extract(sql), ex.extract(sql)
        assert isinstance(a, Elements)
        assert a == b
        assert json.dumps(a.to_dict()) == json.dumps(b.to_dict())
        d = a.to_dict()
        assert d["sql"] == sql
        assert d["parse_status"] == "ok"
        assert d["tables"] == ["singer"]
        assert d["columns"] == {
            "singer.age": ["order", "select"],
            "singer.country": ["filter"],
            "singer.name": ["select"],
        }
        assert d["values"] == [["singer.country", "in", "France"], ["singer.country", "in", "Spain"]]
        assert d["joins"] == []
