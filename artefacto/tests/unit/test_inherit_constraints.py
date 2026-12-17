"""Enumeración determinista de restricciones SQL (006, R2)."""

from schema_agent.inherit.constraints import ConstraintEnumerator
from schema_agent.inherit.types import ConstraintKind, EnumerationStatus
from schema_agent.models import TurnInput
from schema_agent.state.elements import SqlElementExtractor
from unit._schemas import make_schema


def ti(sql: str, turn: int = 2) -> TurnInput:
    return TurnInput(turn, ["earlier"] * (turn - 1), [sql] * (turn - 1), "now", "DDL", "concert_toy")


def enumerator() -> ConstraintEnumerator:
    return ConstraintEnumerator(SqlElementExtractor(make_schema()))


def test_statuses() -> None:
    e = enumerator()
    assert e.enumerate(ti("", 1)).status is EnumerationStatus.FIRST_TURN
    assert e.enumerate(ti("")).status is EnumerationStatus.EMPTY
    bad = e.enumerate(ti("SELECT missing FROM singer"))
    assert bad.status is EnumerationStatus.UNPARSEABLE and bad.error
    assert e.enumerate(ti("SELECT 1")).status is EnumerationStatus.NO_CONSTRAINTS


def test_order_text_and_stability() -> None:
    sql = (
        "SELECT T1.name FROM singer AS T1 JOIN singer_in_concert AS T2 "
        "ON T1.singer_id = T2.singer_id WHERE T1.age > 30 AND "
        "(T1.country = 'Peru' OR T1.country = 'Chile') "
        "GROUP BY T1.name HAVING COUNT(*) > 1 ORDER BY T1.name LIMIT 5"
    )
    e = enumerator()
    a = e.enumerate(ti(sql))
    assert a == e.enumerate(ti(sql))
    assert a.status is EnumerationStatus.OK
    assert [c.kind for c in a.constraints] == [
        ConstraintKind.TABLE,
        ConstraintKind.TABLE,
        ConstraintKind.CONDITION,
        ConstraintKind.CONDITION,
        ConstraintKind.HAVING,
        ConstraintKind.GROUP,
        ConstraintKind.ORDER,
        ConstraintKind.SELECT,
    ]
    assert [c.id for c in a.constraints] == [f"C{i}" for i in range(1, 9)]
    assert "T1." not in " ".join(c.text for c in a.constraints)
    assert "singer.age" in a.constraints[2].text
    assert " OR " in a.constraints[3].text
    assert "LIMIT 5" in a.constraints[-2].text


def test_set_branches_subquery_and_never_raise() -> None:
    e = enumerator()
    for op in ("UNION", "INTERSECT", "EXCEPT"):
        result = e.enumerate(ti(f"SELECT name FROM singer {op} SELECT name FROM stadium"))
        assert result.status is EnumerationStatus.OK
        assert result.constraints[0].id == "R1.C1"
        assert any(c.id == "R2.C1" for c in result.constraints)
    sub = e.enumerate(ti("SELECT name FROM singer WHERE singer_id IN (SELECT singer_id FROM singer_in_concert)"))
    assert sub.status is EnumerationStatus.OK
    assert len([c for c in sub.constraints if c.kind is ConstraintKind.CONDITION]) == 1
    assert "SELECT" in next(c.text for c in sub.constraints if c.kind is ConstraintKind.CONDITION)
    assert e.enumerate(ti("nonsense ???")).status is EnumerationStatus.UNPARSEABLE
