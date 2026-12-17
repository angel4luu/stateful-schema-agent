"""DbSchema: único objeto de esquema (T006; data-model.md, contracts/estado.md); el DDL de S1 no cambia."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from schema_agent.data.schema import DbSchema, build_schema, get_schema
from schema_agent.data.sparc import load_dialogues, load_tables

from ._schemas import make_schema

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
MARK = "-- active in this conversation"


class TestValueObject:
    def test_fields(self) -> None:
        s = make_schema()
        assert s.tables == ("stadium", "singer", "concert", "singer_in_concert", "museum")
        assert s.columns["singer"] == ("singer_id", "name", "country", "age")
        assert ("concert", "stadium_id", "stadium", "stadium_id") in s.foreign_keys
        assert s.fk_complement == 0
        assert "singer_in_concert" in s.names and "capacity" in s.names

    def test_immutable(self) -> None:
        s = make_schema()
        with pytest.raises(AttributeError):
            s.db_id = "x"  # type: ignore[misc]
        with pytest.raises(TypeError):
            s.columns["x"] = ()  # type: ignore[index]
        with pytest.raises(TypeError):
            s.statements["x"] = ""  # type: ignore[index]

    def test_unknown_table_in_columns_rejected(self) -> None:
        with pytest.raises(ValueError):
            DbSchema(db_id="x", tables=("a",), columns={"b": ("c",)}, foreign_keys=frozenset(), statements={"a": ""})


class TestNeighbours:
    @pytest.mark.parametrize(
        ("tables", "depth", "expected"),
        [
            ({"singer"}, 1, {"singer_in_concert"}),
            ({"singer"}, 2, {"singer_in_concert", "concert"}),
            ({"stadium"}, 2, {"concert", "singer_in_concert"}),
            ({"singer", "stadium"}, 1, {"singer_in_concert", "concert"}),
            ({"museum"}, 2, set()),
            (set(), 1, set()),
        ],
    )
    def test_fk_distance_excluding_inputs(self, tables: set[str], depth: int, expected: set[str]) -> None:
        assert make_schema().neighbours(frozenset(tables), depth) == frozenset(expected)

    def test_unknown_table_rejected(self) -> None:
        with pytest.raises(ValueError):
            make_schema().neighbours(frozenset({"planets"}), 1)


class TestDdlFor:
    def test_all_tables_equals_ddl(self) -> None:
        s = make_schema()
        assert s.ddl_for(s.tables) == s.ddl
        assert s.ddl == "\n".join(s.statements[t] for t in s.tables)

    def test_subset_in_schema_order(self) -> None:
        s = make_schema()
        assert s.ddl_for(["singer", "stadium"]) == s.statements["stadium"] + "\n" + s.statements["singer"]

    def test_first_tables_go_first_and_marked(self) -> None:
        s = make_schema()
        out = s.ddl_for(s.tables, first=["singer_in_concert", "singer"], mark=MARK)
        lines = out.split("\n")
        assert lines[:4] == [MARK, s.statements["singer"], MARK, s.statements["singer_in_concert"]]
        assert lines[4:] == [s.statements[t] for t in ("stadium", "concert", "museum")]

    def test_first_without_mark(self) -> None:
        s = make_schema()
        assert s.ddl_for(["stadium", "museum"], first=["museum"]).split("\n") == [
            s.statements["museum"],
            s.statements["stadium"],
        ]

    def test_first_must_be_selected_and_known(self) -> None:
        s = make_schema()
        with pytest.raises(ValueError):
            s.ddl_for(["singer"], first=["stadium"])
        with pytest.raises(ValueError):
            s.ddl_for(["planets"])

    def test_missing_fk_comments_only_for_selected_pairs(self) -> None:
        cols = {"a": ["id"], "b": ["id", "a_id"], "c": ["id"]}
        s = DbSchema(
            db_id="toy",
            tables=("a", "b", "c"),
            columns={t: tuple(c) for t, c in cols.items()},
            foreign_keys=frozenset({("b", "a_id", "a", "id")}),
            statements={t: f"CREATE TABLE {t} (id);" for t in cols},
            missing_fks=(("B", "A_id", "A", "id"),),
        )
        assert s.fk_complement == 1
        assert s.ddl.endswith(
            "-- Claves foráneas de tables.json no declaradas en el DDL:\n-- FOREIGN KEY B.A_id REFERENCES A.id"
        )
        assert "FOREIGN KEY" not in s.ddl_for(["a", "c"])
        assert "FOREIGN KEY B.A_id" in s.ddl_for(["a", "b"])


class TestFromSparc:
    def test_s1_ddl_unchanged(self, sparc_root: Path) -> None:
        """El DDL de las 20 bases de S1 tiene la huella registrada en la ejecución oficial de S1."""
        expected = json.loads((FIXTURES / "s1_ddl_sha256.json").read_text(encoding="utf-8"))["ddl_sha256"]
        assert len(expected) == 20
        got = {db: hashlib.sha256(build_schema(db, sparc_root).ddl.encode("utf-8")).hexdigest() for db in expected}
        assert got == expected

    def test_every_train_db_round_trips(self, sparc_root: Path) -> None:
        dbs = sorted({d.db_id for d in load_dialogues("train", sparc_root)})
        assert len(dbs) == 140
        for db in dbs:
            s = get_schema(db, sparc_root)
            assert s.ddl_for(s.tables) == s.ddl
            assert set(s.tables) == set(s.columns) == set(s.statements)
            for t, c, rt, rc in s.foreign_keys:
                assert c in s.columns[t] and rc in s.columns[rt], (db, t, c, rt, rc)

    def test_concert_singer(self, sparc_root: Path) -> None:
        s = build_schema("concert_singer", sparc_root)
        entry = load_tables(sparc_root)["concert_singer"]
        assert sorted(s.tables) == sorted(t.lower() for t in entry["table_names_original"])
        assert "singer_id" in s.columns["singer"]
        assert ("singer_in_concert", "singer_id", "singer", "singer_id") in s.foreign_keys

    def test_tables_json_fks_included(self, sparc_root: Path) -> None:
        """Toda clave foránea de tables.json (la fuente del complemento de R8) está en `foreign_keys`."""
        tables = load_tables(sparc_root)
        for db in sorted({d.db_id for d in load_dialogues("train", sparc_root)}):
            s = get_schema(db, sparc_root)
            names, cols = tables[db]["table_names_original"], tables[db]["column_names_original"]
            for a, b in tables[db]["foreign_keys"]:
                fk = (names[cols[a][0]].lower(), cols[a][1].lower(), names[cols[b][0]].lower(), cols[b][1].lower())
                assert fk in s.foreign_keys, (db, fk)

    def test_cached_per_database(self, sparc_root: Path) -> None:
        assert get_schema("concert_singer", sparc_root) is get_schema("concert_singer", sparc_root)
