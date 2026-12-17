"""Adaptador del código oficial test-suite-sql-eval (commit e97acc5) para QM, IM y EX por turno (FR-007, FR-008, R1).

Usa las mismas funciones que `evaluation.evaluate()`, sin `plug_value` ni `keep_distinct`, y conserva sus
particularidades: la cadena `value` de la predicción se sustituye por `1`, y una predicción que no se analiza se
compara como SQL vacío (se cuenta en `qm_parse_failed`).

Única intervención, sin editar `vendor/`: la conexión que abre `exec_eval.get_cursor_from_path` se sustituye por una
de solo lectura con el límite de 60 s que el código declara (`exec_eval.TIMEOUT`). La puntuación no cambia (una
consulta que escribe falla igual como predicción), pero las bases de SParC no pueden modificarse (FR-003).
"""

from __future__ import annotations

import copy
import io
import sqlite3
import sys
import time
import warnings
from contextlib import redirect_stdout
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from schema_agent.data.sparc import sparc_root
from schema_agent.models import TURN_GROUPS, Score, turn_group
from schema_agent.paths import ARTEFACTO

VENDOR = ARTEFACTO / "vendor" / "test_suite_sql_eval"
EMPTY_PLACEHOLDER = "SELECT"  # predicción vacía en archivos oficiales: no se analiza ni se ejecuta (0 en QM y EX)
EVAL_CODE = {"repo": "test-suite-sql-eval", "commit": "e97acc5"}

_EMPTY_SQL = {
    "except": None,
    "from": {"conds": [], "table_units": []},
    "groupBy": [],
    "having": [],
    "intersect": None,
    "limit": None,
    "orderBy": [],
    "select": [False, []],
    "union": None,
    "where": [],
}


def ensure_nltk() -> None:
    import nltk

    try:
        nltk.word_tokenize("a b")
    except LookupError:
        nltk.download("punkt_tab", quiet=True)
        nltk.word_tokenize("a b")


def _readonly_cursor(sqlite_path: str):
    import exec_eval  # type: ignore[import-not-found]

    conn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    conn.text_factory = lambda b: b.decode(errors="ignore")
    deadline = time.monotonic() + exec_eval.TIMEOUT
    conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
    return conn.cursor()


@lru_cache(maxsize=1)
def vendor():
    """Importa los módulos oficiales (se importan entre sí sin paquete) y aplica la conexión de solo lectura."""
    if str(VENDOR) not in sys.path:
        sys.path.insert(0, str(VENDOR))
    ensure_nltk()
    with warnings.catch_warnings():  # escapes inválidos en regex del código oficial (Python 3.12), inocuos
        warnings.simplefilter("ignore", SyntaxWarning)
        import evaluation  # type: ignore[import-not-found]
        import exec_eval  # type: ignore[import-not-found]
        import process_sql  # type: ignore[import-not-found]

    exec_eval.get_cursor_from_path = _readonly_cursor
    return evaluation, exec_eval, process_sql


@dataclass
class TurnScore:
    qm: int
    ex: int
    qm_parse_failed: bool
    gold_error: str | None = None


class OfficialMetrics:
    def __init__(self, root: Path | str | None = None):
        self.root = sparc_root(root)
        self.db_dir = self.root / "database"
        evaluation, _, _ = vendor()
        self.kmaps = evaluation.build_foreign_key_map_from_json(str(self.root / "tables.json"))
        self.evaluator = evaluation.Evaluator()
        self._schemas: dict[str, object] = {}

    def db_file(self, db_id: str) -> str:
        return str(self.db_dir / db_id / f"{db_id}.sqlite")

    def _schema(self, db_id: str):
        if db_id not in self._schemas:
            _, _, process_sql = vendor()
            self._schemas[db_id] = process_sql.Schema(process_sql.get_schema(self.db_file(db_id)))
        return self._schemas[db_id]

    def score_turn(self, db_id: str, pred: str, gold: str) -> TurnScore:
        evaluation, exec_eval, process_sql = vendor()
        if not pred.strip():  # el formato oficial no admite predicciones vacías (línea vacía = fin de diálogo)
            return TurnScore(qm=0, ex=0, qm_parse_failed=True)
        p_str = pred.replace("value", "1")
        schema = self._schema(db_id)
        try:
            g_sql = process_sql.get_sql(schema, gold)
        except Exception as e:  # la referencia no se analiza: se informa (R1)  # noqa: BLE001
            return TurnScore(0, 0, False, gold_error=f"get_sql(gold): {type(e).__name__}: {e}")
        try:
            p_sql = process_sql.get_sql(schema, p_str)
            parse_failed = False
        except Exception:  # noqa: BLE001
            p_sql = copy.deepcopy(_EMPTY_SQL)
            parse_failed = True

        try:
            with redirect_stdout(io.StringIO()):
                ex = int(
                    exec_eval.eval_exec_match(
                        db=self.db_file(db_id),
                        p_str=p_str,
                        g_str=gold,
                        plug_value=False,
                        keep_distinct=False,
                        progress_bar_for_each_datapoint=False,
                    )
                )
        except AssertionError as e:  # la referencia no se ejecuta (R1)
            return TurnScore(0, 0, parse_failed, gold_error=f"exec(gold): {e}")

        kmap = self.kmaps[db_id]
        g_valid = evaluation.build_valid_col_units(g_sql["from"]["table_units"], schema)
        g_sql = evaluation.rebuild_sql_col(g_valid, evaluation.rebuild_sql_val(g_sql), kmap)
        p_valid = evaluation.build_valid_col_units(p_sql["from"]["table_units"], schema)
        p_sql = evaluation.rebuild_sql_col(p_valid, evaluation.rebuild_sql_val(p_sql), kmap)
        qm = int(self.evaluator.eval_exact_match(p_sql, g_sql))
        return TurnScore(qm=1 if qm else 0, ex=ex, qm_parse_failed=parse_failed)

    def score_ex(self, db_id: str, pred: str, gold: str) -> int:
        """Solo EX, con el mismo `eval_exec_match` oficial y sin analizar la referencia: para conjuntos cuyo SQL el
        analizador oficial no lee (EHR-SeqSQL, 005 US4). Falla si la referencia no se ejecuta."""
        _, exec_eval, _ = vendor()
        if not pred.strip():
            return 0
        with redirect_stdout(io.StringIO()):
            return int(
                exec_eval.eval_exec_match(
                    db=self.db_file(db_id),
                    p_str=pred,  # sin el cambio de `value` de SParC: MIMIC tiene columnas como `valuenum`
                    g_str=gold,
                    plug_value=False,
                    keep_distinct=False,
                    progress_bar_for_each_datapoint=False,
                )
            )


def _score(correct: int, total: int) -> Score:
    return Score(correct=correct, total=total, pct=(100.0 * correct / total) if total else 0.0)


def aggregate(turns: list[dict]) -> dict:
    """Agrega turnos {dialogue_index, turn, qm, ex, qm_parse_failed} como `evaluate()`.

    IM = `joint_all` de coincidencia exacta (todos los turnos del diálogo con QM = 1); `im_ex`, lo mismo con EX."""
    by_dialogue: dict[int, list[dict]] = {}
    for t in turns:
        by_dialogue.setdefault(t["dialogue_index"], []).append(t)
    groups = {g: {"qm": 0, "ex": 0, "n_turns": 0} for g in TURN_GROUPS}
    for t in turns:
        g = groups[turn_group(t["turn"])]
        g["qm"] += t["qm"]
        g["ex"] += t["ex"]
        g["n_turns"] += 1
    by_turn_group = {
        k: {
            "qm": _score(v["qm"], v["n_turns"]).to_dict(),
            "ex": _score(v["ex"], v["n_turns"]).to_dict(),
            "n_turns": v["n_turns"],
        }
        for k, v in groups.items()
    }
    n = len(turns)
    nd = len(by_dialogue)
    return {
        "qm": _score(sum(t["qm"] for t in turns), n),
        "ex": _score(sum(t["ex"] for t in turns), n),
        "im": _score(sum(all(t["qm"] for t in ts) for ts in by_dialogue.values()), nd),
        "im_ex": _score(sum(all(t["ex"] for t in ts) for ts in by_dialogue.values()), nd),
        "by_turn_group": by_turn_group,
        "qm_parse_failed": sum(1 for t in turns if t.get("qm_parse_failed")),
    }


def write_official_files(dialogues: list[tuple[str, list[str], list[str]]], gold_path: Path, pred_path: Path) -> None:
    """Escribe los archivos de referencia y predicción en el formato de `evaluate()` (db_id, gold, pred por diálogo)."""
    g_lines, p_lines = [], []
    for db_id, gold, pred in dialogues:
        g_lines += [f"{g}\t{db_id}" for g in gold] + [""]
        p_lines += [p.replace("\n", " ").replace("\t", " ") if p.strip() else EMPTY_PLACEHOLDER for p in pred] + [""]
    gold_path.write_text("\n".join(g_lines) + "\n", encoding="utf-8")
    pred_path.write_text("\n".join(p_lines) + "\n", encoding="utf-8")


def official_evaluate(gold_path: Path, pred_path: Path, root: Path | str | None = None) -> dict:
    """Ejecuta `evaluation.evaluate()` oficial (`--etype all`) y devuelve su diccionario `scores`."""
    evaluation, _, _ = vendor()
    root = sparc_root(root)
    kmaps = evaluation.build_foreign_key_map_from_json(str(root / "tables.json"))
    captured: dict = {}
    original = evaluation.print_scores
    evaluation.print_scores = lambda scores, etype, include_turn_acc=True: captured.update(scores)
    try:
        with redirect_stdout(io.StringIO()):
            evaluation.evaluate(
                str(gold_path), str(pred_path), str(root / "database"), "all", kmaps, False, False, False
            )
    finally:
        evaluation.print_scores = original
    return captured
