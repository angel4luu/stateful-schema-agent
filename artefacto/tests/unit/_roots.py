"""Raíces de datos de juguete con el formato de la copia de SParC (005): `tables.json` de Spider y una base SQLite por
`db_id`, para probar la inyección de la raíz y la ampliación del esquema sin depender de SParC."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

# {db_id: {tabla: ([columnas], [filas])}}; la primera columna es la clave primaria.
Tables = dict[str, tuple[list[str], list[tuple[object, ...]]]]
# (tabla, columna, tabla referida, columna referida)
Fks = list[tuple[str, str, str, str]]

TOY: dict[str, Tables] = {
    "toy_music": {
        "band": (["band_id", "band_name", "country"], [(1, "Alfa", "Peru"), (2, "Beta", "Chile")]),
        "album": (["album_id", "title", "band_id"], [(1, "Uno", 1), (2, "Dos", 1), (3, "Tres", 2)]),
    },
    "toy_zoo": {
        "keeper": (["keeper_id", "keeper_name"], [(1, "Rosa")]),
        "animal": (["animal_id", "species", "keeper_id"], [(1, "llama", 1), (2, "condor", 1)]),
        "pen": (["pen_id", "area"], [(1, 30)]),
    },
    "toy_shop": {
        "product": (["product_id", "product_name", "price"], [(i, f"p{i}", i * 10) for i in range(1, 6)]),
    },
}
TOY_FKS: dict[str, Fks] = {
    "toy_music": [("album", "band_id", "band", "band_id")],
    "toy_zoo": [("animal", "keeper_id", "keeper", "keeper_id")],
    "toy_shop": [],
}


def _ddl(table: str, cols: list[str], fks: Fks) -> str:
    parts = [f"{cols[0]} INTEGER PRIMARY KEY"] + [f"{c} TEXT" for c in cols[1:]]
    parts += [f"FOREIGN KEY ({c}) REFERENCES {rt}({rc})" for t, c, rt, rc in fks if t == table]
    return f"CREATE TABLE {table} ({', '.join(parts)})"


def tables_entry(db_id: str, tables: Tables, fks: Fks) -> dict:
    names = list(tables)
    column_names: list[list[object]] = [[-1, "*"]]
    index: dict[tuple[str, str], int] = {}
    for ti, t in enumerate(names):
        for c in tables[t][0]:
            index[(t, c)] = len(column_names)
            column_names.append([ti, c])
    return {
        "db_id": db_id,
        "table_names_original": names,
        "table_names": [t.replace("_", " ") for t in names],
        "column_names_original": column_names,
        "column_names": [[i, str(c).replace("_", " ")] for i, c in column_names],
        "column_types": ["text"] + ["number" if c.endswith("_id") else "text" for t in names for c in tables[t][0]],
        "primary_keys": [index[(t, tables[t][0][0])] for t in names],
        "foreign_keys": [[index[(t, c)], index[(rt, rc)]] for t, c, rt, rc in fks],
    }


def make_root(base: Path, dbs: dict[str, Tables] | None = None, fks: dict[str, Fks] | None = None) -> Path:
    """Escribe `train.json` vacío, `tables.json` y `database/<db>/<db>.sqlite` bajo `base`."""
    dbs = TOY if dbs is None else dbs
    fks = TOY_FKS if fks is None else fks
    entries = []
    for db_id, tables in dbs.items():
        path = base / "database" / db_id / f"{db_id}.sqlite"
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        for t, (cols, rows) in tables.items():
            conn.execute(_ddl(t, cols, fks.get(db_id, [])))
            conn.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(cols))})", rows)
        conn.commit()
        conn.close()
        entries.append(tables_entry(db_id, tables, fks.get(db_id, [])))
    (base / "tables.json").write_text(json.dumps(entries), encoding="utf-8")
    (base / "train.json").write_text("[]", encoding="utf-8")
    return base
