"""T040 (005, R9): adaptador de EHR-SeqSQL al formato de SParC, con un fichero sintético con su forma.

`data.json` de EHR-SeqSQL guarda una interacción por registro, con las preguntas en `question` y el SQL ejecutable en
`seqsql` (en `sql`, las referencias a turnos anteriores quedan como `PREV_RESULTk` / `PREV_QUERYk`). El adaptador toma
la partición aleatoria pedida, excluye y cuenta los turnos sin SQL, deja las interacciones de al menos `min_turns`
turnos, escribe `train.json` (no el dev de SParC) y `tables.json` en una raíz propia, enlaza la base y elige `n`
interacciones con semilla."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from schema_agent.data.sparc import load_dialogues, load_tables, sha256_file
from schema_agent.external.ehrseqsql import DB_ID, import_ehrseqsql


def _record(i: int, split: str, questions: list[str], seqsql: list[str]) -> dict:
    return {
        "id": f"id{i}",
        "seed_question": questions[0],
        "value": {},
        "question": questions,
        "question_template": questions,
        "sql": [q.replace("x", "PREV_RESULT1") for q in seqsql],
        "seqsql": seqsql,
        "department": "d",
        "importance": "i",
        "compositional_split": "train",
        "random_split": split,
    }


@pytest.fixture
def src(tmp_path: Path) -> Path:
    d = tmp_path / "descarga"
    d.mkdir()
    conn = sqlite3.connect(d / "mimic_iii.sqlite")
    conn.execute("CREATE TABLE PATIENTS (ROW_ID INT, SUBJECT_ID INT PRIMARY KEY, GENDER TEXT)")
    conn.execute(
        "CREATE TABLE ADMISSIONS (ROW_ID INT, SUBJECT_ID INT, HADM_ID INT, "
        "FOREIGN KEY (SUBJECT_ID) REFERENCES PATIENTS(SUBJECT_ID))"
    )
    conn.execute("INSERT INTO PATIENTS VALUES (1, 10, 'F')")
    conn.commit()
    conn.close()
    q = "select gender from patients"
    data = [
        _record(0, "test", ["a1", "a2", "a3"], [q, q, q]),
        _record(1, "train", ["b1", "b2"], [q, q]),
        _record(2, "test", ["c1"], [q]),  # un turno: no elegible
        _record(3, "test", ["d1", "d2", "d3"], [q, "", q]),  # un turno sin SQL: se excluye y se cuenta
        _record(4, "test", ["e1", "e2"], [q, q]),
        _record(5, "test", ["f1", "f2", "f3", "f4"], [q, q, q, q]),
    ]
    (d / "data.json").write_text(json.dumps(data), encoding="utf-8")
    return d


def test_writes_sparc_root_and_sample(src: Path, tmp_path: Path) -> None:
    out = tmp_path / "raiz"
    res = import_ehrseqsql(src, out, split="test", n=3, seed=2026, retrieved_at="2026-12-07")

    dialogues = load_dialogues("train", out)
    expected = [["a1", "a2", "a3"], ["d1", "d3"], ["e1", "e2"], ["f1", "f2", "f3", "f4"]]
    assert [d.questions for d in dialogues] == expected
    assert {d.db_id for d in dialogues} == {DB_ID}
    assert dialogues[0].gold_sql[0] == "select gender from patients"
    assert (out / "database" / DB_ID / f"{DB_ID}.sqlite").is_file()

    entry = load_tables(out)[DB_ID]
    assert entry["table_names_original"] == ["PATIENTS", "ADMISSIONS"]
    assert entry["column_names_original"][0] == [-1, "*"]
    assert [1, "SUBJECT_ID"] in entry["column_names_original"]
    cols = entry["column_names_original"]
    assert entry["foreign_keys"] == [[cols.index([1, "SUBJECT_ID"]), cols.index([0, "SUBJECT_ID"])]]
    assert entry["primary_keys"] == [cols.index([0, "SUBJECT_ID"])]

    p = res.provenance
    assert p["excluded_turns"] == 1 and p["interactions_split"] == 5 and p["interactions_eligible"] == 4
    assert p["schema"] == {"tables": 2, "columns": 6, "foreign_keys": 1}
    assert set(p["files"]) == {"data.json", "mimic_iii.sqlite"}
    assert p["files"]["data.json"] == sha256_file(src / "data.json")
    assert p["retrieved_at"] == "2026-12-07" and p["source_url"]["data.json"].startswith("https://")

    s = res.sample
    assert s.split == "train" and s.n == 3 and s.seed == 2026
    assert s.source_sha256 == sha256_file(out / "train.json")
    assert len({d["index"] for d in s.dialogues}) == 3
    assert all(d["n_turns"] == dialogues[d["index"]].n_turns for d in s.dialogues)


def test_selection_is_reproducible(src: Path, tmp_path: Path) -> None:
    a = import_ehrseqsql(src, tmp_path / "a", split="test", n=2, seed=2026, retrieved_at="x").sample.dialogues
    b = import_ehrseqsql(src, tmp_path / "b", split="test", n=2, seed=2026, retrieved_at="x").sample.dialogues
    assert a == b


def test_n_larger_than_eligible_fails(src: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        import_ehrseqsql(src, tmp_path / "raiz", split="test", n=10, seed=2026, retrieved_at="x")


def test_score_ex_without_gold_parse(src: Path, tmp_path: Path) -> None:
    """EX por ejecución aunque el analizador oficial no lea la referencia (funciones de ventana de EHR-SeqSQL)."""
    from schema_agent.metrics.official import OfficialMetrics

    out = tmp_path / "raiz"
    import_ehrseqsql(src, out, split="test", n=1, seed=2026, retrieved_at="x")
    m = OfficialMetrics(out)
    gold = "SELECT gender, DENSE_RANK() OVER (ORDER BY subject_id) AS c1 FROM patients"
    assert m.score_turn(DB_ID, gold, gold).gold_error  # el analizador oficial no la lee
    assert m.score_ex(DB_ID, gold, gold) == 1
    assert m.score_ex(DB_ID, "SELECT gender, 1 FROM patients", gold) == 1  # mismo resultado
    assert m.score_ex(DB_ID, "SELECT subject_id FROM patients", gold) == 0
    assert m.score_ex(DB_ID, "SELECT nada FROM patients", gold) == 0  # la predicción falla
    assert m.score_ex(DB_ID, "", gold) == 0
