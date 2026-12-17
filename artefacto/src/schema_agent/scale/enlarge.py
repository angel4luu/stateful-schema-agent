"""Ampliación del esquema con tablas de distracción (005, FR-001–FR-003; research.md, R3).

Cada base destino recibe, por nivel, tablas de otras bases de SParC *train* de los grupos de ajuste y de confirmación
(nunca del grupo de rescate ni de *dev*), con el nombre prefijado por su base de origen (`<origen>__<tabla>`), como en
SpiderUnion (Kothyari et al., 2023). El orden de las distracciones depende solo de la semilla y de la base destino, de
modo que el nivel mayor contiene las tablas del menor.
"""

from __future__ import annotations

import copy
import json
import random
import shutil
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from schema_agent.data.sparc import db_path, sha256_file, sparc_root
from schema_agent.paths import MUESTRAS
from schema_agent.scale.levels import ENLARGED_ROOT, Level, total_tables

SEP = "__"
DEFAULT_SEED = 2026
ROW_CAP = 10_000  # filas copiadas como máximo por tabla de distracción (R3, paso 5)
POOL_GROUPS = ("tuning", "confirmation")  # grupos de bases fuente (nunca "rescue")

Source = tuple[str, str]  # (base de origen, tabla tal como figura en tables.json)


def distractor_order(
    target: str, pool: Sequence[str], tables_of: Mapping[str, Sequence[str]], seed: int = DEFAULT_SEED
) -> tuple[Source, ...]:
    """Bases fuente del *pool* (sin la destino) permutadas con la semilla y la base destino; dentro de cada base, sus
    tablas en el orden de `tables.json`. No depende del nivel (R3, pasos 1–2)."""
    dbs = sorted(d for d in set(pool) if d != target)
    random.Random(f"{seed}:{target}").shuffle(dbs)
    return tuple((d, t) for d in dbs for t in tables_of[d])


@dataclass(frozen=True, slots=True)
class DistractorPlan:
    target: str
    seed: int
    pool: tuple[str, ...]
    order: tuple[Source, ...]

    @classmethod
    def build(
        cls, target: str, pool: Sequence[str], tables_of: Mapping[str, Sequence[str]], seed: int = DEFAULT_SEED
    ) -> DistractorPlan:
        return cls(target, seed, tuple(sorted(set(pool))), distractor_order(target, pool, tables_of, seed))

    def take(self, level: Level | str | int, n_original: int) -> tuple[Source, ...]:
        """Prefijo de `order` que completa el total del nivel (o el total dado) con las `n_original` tablas de la base;
        vacío si la base ya lo alcanza. Si no hay tablas suficientes, `ValueError`."""
        total = level if isinstance(level, int) else total_tables(level)
        if total is None or total <= n_original:
            return ()
        need = total - n_original
        if need > len(self.order):
            raise ValueError(f"{self.target}: faltan tablas de distracción ({need} > {len(self.order)})")
        return self.order[:need]


def prefixed(db: str, table: str) -> str:
    """Nombre de una tabla de distracción: `<base de origen>__<tabla>`, en minúsculas."""
    return f"{db}{SEP}{table}".lower()


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def check_names(original: Iterable[str], added: Sequence[str]) -> None:
    """Los nombres añadidos no repiten ni coinciden con una tabla original (sin distinguir mayúsculas)."""
    orig = {t.lower() for t in original}
    low = [t.lower() for t in added]
    if clash := sorted(orig & set(low)):
        raise ValueError(f"tablas de distracción con el nombre de una original: {clash}")
    if len(set(low)) != len(low):
        raise ValueError("tablas de distracción repetidas")


def rewrite_ddl(
    new_name: str,
    columns: Sequence[tuple[str, str, int]],
    fks: Sequence[tuple[str, str, str]],
    renames: Mapping[str, str],
) -> str:
    """`CREATE TABLE` de una distracción desde `PRAGMA table_info` (columna, tipo, posición en la clave primaria) y
    `PRAGMA foreign_key_list` (columna, tabla referida, columna referida): conserva columnas, tipos y clave primaria;
    solo mantiene las claves foráneas hacia tablas de la misma base de origen incluidas (`renames`, en minúsculas), con
    su nombre nuevo; nunca hay claves hacia las tablas originales (R3, paso 4)."""
    parts = [f"{quote(c)} {t}".rstrip() for c, t, _ in columns]
    pk = [c for c, _, k in sorted((x for x in columns if x[2]), key=lambda x: x[2])]
    if pk:
        parts.append(f"PRIMARY KEY ({', '.join(quote(c) for c in pk)})")
    for col, ref_table, ref_col in fks:
        target = renames.get(ref_table.lower())
        if target:
            ref = f"{quote(target)}({quote(ref_col)})" if ref_col else quote(target)
            parts.append(f"FOREIGN KEY ({quote(col)}) REFERENCES {ref}")
    return f"CREATE TABLE {quote(new_name)} ({', '.join(parts)})"


def extend_tables_entry(
    entry: Mapping[str, Any], sources: Mapping[str, Mapping[str, Any]], taken: Sequence[Source]
) -> dict[str, Any]:
    """Entrada de `tables.json` de la base destino más las tablas `taken`, con nombres prefijados y los índices del
    formato de Spider recalculados (columnas, claves primarias y foráneas); las claves foráneas solo se conservan si
    sus dos tablas están incluidas (R3, paso 6). La parte original no cambia."""
    new: dict[str, Any] = copy.deepcopy(dict(entry))
    colmap: dict[tuple[str, int], int] = {}
    for db, table in taken:
        src = sources[db]
        names = [t.lower() for t in src["table_names_original"]]
        ti = names.index(table.lower())
        new_ti = len(new["table_names_original"])
        new["table_names_original"].append(prefixed(db, src["table_names_original"][ti]))
        new["table_names"].append(f"{db.replace('_', ' ')} {src['table_names'][ti]}")
        for ci, (cti, cname) in enumerate(src["column_names_original"]):
            if cti == ti:
                colmap[(db, ci)] = len(new["column_names_original"])
                new["column_names_original"].append([new_ti, cname])
                new["column_names"].append([new_ti, src["column_names"][ci][1]])
                new["column_types"].append(src["column_types"][ci])
    for db in dict.fromkeys(d for d, _ in taken):
        src = sources[db]
        for pk in src["primary_keys"]:
            cols = pk if isinstance(pk, list) else [pk]
            if all((db, c) in colmap for c in cols):
                mapped = [colmap[(db, c)] for c in cols]
                new["primary_keys"].append(mapped if isinstance(pk, list) else mapped[0])
        for a, b in src["foreign_keys"]:
            if (db, a) in colmap and (db, b) in colmap:
                new["foreign_keys"].append([colmap[(db, a)], colmap[(db, b)]])
    return new


@dataclass(frozen=True, slots=True)
class EnlargedDb:
    """Manifiesto de una base ampliada en un nivel (data-model.md)."""

    db_id: str
    level: str
    original_tables: int
    added: tuple[str, ...]
    truncated: tuple[str, ...]
    columns_total: int
    sqlite_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "db_id": self.db_id,
            "level": self.level,
            "original_tables": self.original_tables,
            "added": list(self.added),
            "truncated": list(self.truncated),
            "columns_total": self.columns_total,
            "sqlite_sha256": self.sqlite_sha256,
        }


def pool_from_groups(path: Path | str = MUESTRAS / "s2_grupos_s2026.json") -> tuple[str, ...]:
    """Bases fuente: las de los grupos de ajuste y de confirmación de 003 (nunca las de rescate)."""
    groups = json.loads(Path(path).read_text(encoding="utf-8"))["groups"]
    return tuple(sorted({db for g in POOL_GROUPS for db in groups[g]}))


class SchemaEnlarger:
    """Escribe la raíz de un nivel (contracts/ampliacion.md) de forma atómica: en un directorio temporal que solo se
    renombra al terminar; si la raíz ya existe, el resultado debe coincidir con su manifiesto (si no, `ValueError`)."""

    def __init__(
        self,
        sparc_root: Path | str | None,
        out_base: Path | str = ENLARGED_ROOT,
        pool: Sequence[str] | None = None,
        seed: int = DEFAULT_SEED,
        totals: Mapping[Level, int] | None = None,
        row_cap: int = ROW_CAP,
    ) -> None:
        self.src = Path(sparc_root) if sparc_root else None
        self.out_base = Path(out_base)
        self.pool = tuple(sorted(pool if pool is not None else pool_from_groups()))
        self.seed = seed
        self.totals = dict(totals or {})
        self.row_cap = row_cap

    def _total(self, level: Level) -> int:
        total = self.totals.get(level) or total_tables(level)
        if total is None:
            raise ValueError("el nivel original no se amplía")
        return total

    def build(self, level: Level | str, db_ids: Iterable[str]) -> dict[str, Any]:
        lv = Level(level)
        total = self._total(lv)
        root = sparc_root(self.src)
        entries = {e["db_id"]: e for e in json.loads((root / "tables.json").read_text(encoding="utf-8"))}
        tables_of = {db: entries[db]["table_names_original"] for db in self.pool}
        final, tmp = self.out_base / lv.value, self.out_base / f".{lv.value}.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            (tmp / "database").mkdir(parents=True)
            for name in ("train.json", "dev.json"):
                if (root / name).exists():
                    (tmp / name).symlink_to((root / name).resolve())
            new_entries = dict(entries)
            dbs = []
            for db in sorted(set(db_ids)):
                plan = DistractorPlan.build(db, self.pool, tables_of, self.seed)
                taken = plan.take(total, len(entries[db]["table_names_original"]))
                new_entries[db] = extend_tables_entry(entries[db], {d: entries[d] for d, _ in taken}, taken)
                dbs.append(self._build_db(db, lv, taken, tmp, new_entries[db]).to_dict())
            tables = tmp / "tables.json"
            tables.write_text(json.dumps(list(new_entries.values()), ensure_ascii=False), encoding="utf-8")
            manifest = {
                "level": lv.value,
                "total_tables": total,
                "seed": self.seed,
                "row_cap": self.row_cap,
                "pool": list(self.pool),
                "source_tables_sha256": sha256_file(root / "tables.json"),
                "tables_sha256": sha256_file(tables),
                "dbs": dbs,
            }
            (tmp / "manifiesto.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        if final.exists():
            shutil.rmtree(tmp)
            old: dict[str, Any] = json.loads((final / "manifiesto.json").read_text(encoding="utf-8"))
            if old != manifest:
                raise ValueError(f"la raíz {final} ya existe con otra huella; bórrela para reconstruirla")
            return old
        tmp.rename(final)
        return manifest

    def _build_db(
        self, db: str, level: Level, taken: Sequence[Source], tmp: Path, entry: Mapping[str, Any]
    ) -> EnlargedDb:
        dst = tmp / "database" / db / f"{db}.sqlite"
        dst.parent.mkdir(parents=True)
        shutil.copyfile(db_path(db, self.src), dst)
        conn = sqlite3.connect(dst)
        truncated: list[str] = []
        try:
            originals = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            check_names(originals, [prefixed(d, t) for d, t in taken])
            for source in dict.fromkeys(d for d, _ in taken):
                names = [t for d, t in taken if d == source]
                renames = {t.lower(): prefixed(source, t) for t in names}
                conn.execute("ATTACH DATABASE ? AS src", (str(db_path(source, self.src)),))
                for t in names:
                    if self._copy_table(conn, t, renames):
                        truncated.append(renames[t.lower()])
                conn.commit()
                conn.execute("DETACH DATABASE src")
        finally:
            conn.close()
        return EnlargedDb(
            db_id=db,
            level=level.value,
            original_tables=len(entry["table_names_original"]) - len(taken),
            added=tuple(prefixed(d, t) for d, t in taken),
            truncated=tuple(truncated),
            columns_total=len(entry["column_names_original"]) - 1,
            sqlite_sha256=sha256_file(dst),
        )

    def _copy_table(self, conn: sqlite3.Connection, table: str, renames: Mapping[str, str]) -> bool:
        """Crea la distracción y copia como máximo `row_cap` filas en orden de `rowid`; devuelve si se truncó."""
        row = conn.execute(
            "SELECT name FROM src.sqlite_master WHERE type='table' AND lower(name)=?", (table.lower(),)
        ).fetchone()
        if row is None:
            raise ValueError(f"la tabla {table} de tables.json no está en su base")
        real, new = row[0], renames[table.lower()]
        info = conn.execute(f"PRAGMA src.table_info({quote(real)})").fetchall()
        fks = conn.execute(f"PRAGMA src.foreign_key_list({quote(real)})").fetchall()
        conn.execute(
            rewrite_ddl(new, [(r[1], r[2], r[5]) for r in info], [(f[3], f[2], f[4] or "") for f in fks], renames)
        )
        cols = ", ".join(quote(r[1]) for r in info)
        n = conn.execute(f"SELECT count(*) FROM src.{quote(real)}").fetchone()[0]
        select = f"INSERT INTO main.{quote(new)} ({cols}) SELECT {cols} FROM src.{quote(real)}"
        try:
            conn.execute(f"{select} ORDER BY rowid LIMIT ?", (self.row_cap,))
        except sqlite3.OperationalError:  # tablas WITHOUT ROWID
            conn.execute(f"{select} LIMIT ?", (self.row_cap,))
        return bool(n > self.row_cap)
