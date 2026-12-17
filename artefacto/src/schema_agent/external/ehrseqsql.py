"""Adaptador de EHR-SeqSQL al formato de SParC (005, FR-015, FR-016, R9): exploratorio, sin redistribuir datos.

Fuente: `data.json` del repositorio de EHR-SeqSQL (sin licencia declarada) y la base `mimic_iii.sqlite` preprocesada
de EHRSQL (CC BY 4.0, valores de pacientes barajados). Cada registro de `data.json` es una interacción: las preguntas
están en `question` y el SQL ejecutable en `seqsql`; en `sql`, las referencias a turnos anteriores quedan como
`PREV_RESULTk` / `PREV_QUERYk` y no se ejecutan. La raíz resultante (fuera del repositorio) tiene `train.json` (nombre
de partición del arnés; no es el dev de SParC, reservado para S8) con todas las interacciones elegibles de la partición
pedida, `tables.json` generado desde la base y un enlace a la base; la muestra elige `n` de ellas con semilla.
"""

from __future__ import annotations

import json
import random
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from schema_agent.data.sample import Sample
from schema_agent.data.sparc import sha256_file

DB_ID = "mimic_iii"
DATA_FILE, DB_FILE = "data.json", "mimic_iii.sqlite"
SOURCE_URL = {
    DATA_FILE: "https://github.com/seonhee99/EHR-SeqSQL (data.json)",
    DB_FILE: "https://github.com/glee4810/EHRSQL (Option 1: mimic_iii.sqlite, Google Drive "
    "17FkHhaQrmSz5-W2b7WEy90duKfvjBn5x)",
}


@dataclass(frozen=True, slots=True)
class ImportResult:
    sample: Sample
    provenance: dict[str, Any]


def tables_entry(db: Path, db_id: str = DB_ID) -> dict[str, Any]:
    """Entrada de `tables.json` (formato de Spider) leída de la base: tablas, columnas, tipos y claves declaradas."""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid"
            )
        ]
        cols: list[list[Any]] = [[-1, "*"]]
        types, pks, fks_raw = ["text"], [], []
        for ti, t in enumerate(tables):
            for _, name, ctype, _, _, pk in conn.execute(f'PRAGMA table_info("{t}")'):
                if pk:
                    pks.append(len(cols))
                cols.append([ti, name])
                types.append(
                    "number"
                    if any(k in (ctype or "").upper() for k in ("INT", "REAL", "NUM", "DOUB", "FLOA"))
                    else "time"
                    if "TIME" in (ctype or "").upper()
                    else "text"
                )
            fks_raw += [(t, r[3], r[2], r[4]) for r in conn.execute(f'PRAGMA foreign_key_list("{t}")')]
    finally:
        conn.close()
    index = {(tables[ti].lower(), c.lower()): i for i, (ti, c) in enumerate(cols) if ti >= 0}
    fks = [
        [index[(t.lower(), c.lower())], index[(rt.lower(), rc.lower())]]
        for t, c, rt, rc in fks_raw
        if (t.lower(), c.lower()) in index and (rt.lower(), (rc or "").lower()) in index
    ]
    return {
        "db_id": db_id,
        "table_names_original": tables,
        "table_names": [t.lower().replace("_", " ") for t in tables],
        "column_names_original": cols,
        "column_names": [[ti, c.lower().replace("_", " ")] for ti, c in cols],
        "column_types": types,
        "primary_keys": pks,
        "foreign_keys": fks,
    }


def import_ehrseqsql(
    src: Path | str,
    out: Path | str,
    *,
    split: str = "test",
    n: int = 150,
    seed: int = 2026,
    min_turns: int = 2,
    retrieved_at: str,
) -> ImportResult:
    """Escribe la raíz en formato de SParC y devuelve la muestra y la procedencia (sin preguntas ni SQL)."""
    src, out = Path(src), Path(out)
    records = [r for r in json.loads((src / DATA_FILE).read_text(encoding="utf-8")) if r["random_split"] == split]
    excluded = 0
    interactions = []
    for r in records:
        turns = [
            {"utterance": q, "query": s.strip()}
            for q, s in zip(r["question"], r["seqsql"], strict=True)
            if s and s.strip() and s.strip().lower() not in ("null", "nan")
        ]
        excluded += len(r["question"]) - len(turns)
        if len(turns) >= min_turns:
            interactions.append({"database_id": DB_ID, "interaction": turns, "source_id": r["id"]})
    if n > len(interactions):
        raise ValueError(f"se piden {n} interacciones y solo hay {len(interactions)} elegibles")
    out.mkdir(parents=True, exist_ok=True)
    (out / "train.json").write_text(json.dumps(interactions, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    entry = tables_entry(src / DB_FILE)
    (out / "tables.json").write_text(json.dumps([entry], indent=1) + "\n", encoding="utf-8")
    link = out / "database" / DB_ID / f"{DB_ID}.sqlite"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to((src / DB_FILE).resolve())
    chosen = sorted(random.Random(seed).sample(range(len(interactions)), n))
    sample = Sample(
        split="train",
        seed=seed,
        n=n,
        source_sha256=sha256_file(out / "train.json"),
        dialogues=[{"index": i, "db_id": DB_ID, "n_turns": len(interactions[i]["interaction"])} for i in chosen],
        group="ehrseqsql",
        criteria=f"EHR-SeqSQL, partición aleatoria «{split}»: interacciones de {min_turns} o más turnos con SQL "
        f"ejecutable (seqsql); {n} elegidas con la semilla {seed} (005, R9). Exploratorio, sin veredicto.",
    )
    provenance = {
        "source_url": SOURCE_URL,
        "retrieved_at": retrieved_at,
        "files": {f: sha256_file(src / f) for f in (DATA_FILE, DB_FILE)},
        "split": split,
        "interactions_split": len(records),
        "interactions_eligible": len(interactions),
        "min_turns": min_turns,
        "excluded_turns": excluded,
        "sql_field": "seqsql",
        "schema": {
            "tables": len(entry["table_names_original"]),
            "columns": len(entry["column_names_original"]) - 1,
            "foreign_keys": len(entry["foreign_keys"]),
        },
        "licenses": {DATA_FILE: "no declarada (solo exploratorio; datos fuera del repositorio)", DB_FILE: "CC BY 4.0"},
    }
    return ImportResult(sample, provenance)
