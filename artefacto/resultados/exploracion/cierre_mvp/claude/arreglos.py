# ruff: noqa: E501  (tablas en Markdown: una fila por línea)
"""Analysis E (Claude Code's version): offline fixes beyond exact value search (no model calls).

Value fixes, applied to the final SQL and replayed at their point in the stored agentic trace:
- V0 exact value search (`ValueFixer` as is);
- V1 = V0 + containment: the unique column value that contains the literal or is contained in it (case and spaces ignored);
- V2 = V0 + similarity: the unique best column value with difflib ratio >= 0.85 (columns with at most 5000 values);
- V3 = V1, then V2;  V4 = V3, also on LIKE patterns (the % signs are kept).
Fallback rules of Ag+E2, replayed on top of V0:
- R0 as stored;  R1 no fallback on an empty first attempt;  R2 fallback, but keep the first attempt if the full-schema
  SQL is empty or fails;  R3 fallback only if the first attempt has a literal that V0 could not match.
All thresholds are fixed in advance. CoSQL runs (g_ag, g_e2): aggregates only.

Usage, from artefacto/:  python resultados/exploracion/cierre_mvp/claude/arreglos.py
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import sqlglot
from comun import GATE, OUT, TUNING, delta, dump, load
from flujo import replay
from sqlglot import exp

from schema_agent.data.schema import get_schema
from schema_agent.data.sparc import db_path
from schema_agent.fewshot.values import ValueFixer
from schema_agent.harness.sql_exec import execute
from schema_agent.metrics.official import OfficialMetrics

SPARC = Path("../datos_externos/sparc_ampliado/n100")
COSQL = Path("../datos_externos/cosql_ampliado/n100")
TARGETS = {
    "ag": (TUNING["ag"], SPARC, True),
    "base": (TUNING["base"], SPARC, True),
    "g_ag": (GATE["g_ag"], COSQL, False),
    "g_e2": (GATE["g_e2"], COSQL, False),
}
LEVELS = ("V0", "V1", "V2", "V3", "V4")
RULES = {
    "R0": (True, "stored"),
    "R1": (False, "stored"),
    "R2": (True, "keep_first_if_full_fails"),
    "R3": (True, "only_if_unmatched"),
}  # name: (empty_fallback, fallback_rule), all with V0
RATIO = 0.85
MAX_VALUES = 5000
_DQ = re.compile(r'"([^"]*)"')


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s.lower())


class LooseFixer(ValueFixer):
    """`ValueFixer` plus looser matching when the exact, case-insensitive search finds nothing."""

    def __init__(self, db_file: Path, schema, level: int) -> None:
        super().__init__(db_file, schema)
        self.level = level
        self._values: dict[tuple[str, str], list[str]] = {}
        self._current: list[tuple[str, str, str, str]] = []
        self.log: dict[str, list[tuple[str, str, str, str]]] = {}  # sql -> (column, literal, value, kind)

    def _distinct(self, conn: sqlite3.Connection, table: str, column: str) -> list[str]:
        key = (table, column.lower())
        if key not in self._values:
            rows = conn.execute(f"SELECT DISTINCT {_q(column)} FROM {_q(table)}").fetchall()
            self._values[key] = sorted(r[0] for r in rows if isinstance(r[0], str))
        return self._values[key]

    def _loose(self, conn: sqlite3.Connection, table: str, column: str, literal: str) -> tuple[str | None, str | None]:
        vals = self._distinct(conn, table, column)
        if self.level in (1, 3, 4):
            n = _norm(literal)
            if n:
                hits = [v for v in vals if (nv := _norm(v)) and (n in nv or nv in n)]
                if len(hits) == 1:
                    return hits[0], "contencion"
        if self.level in (2, 3, 4) and len(vals) <= MAX_VALUES:
            a = literal.strip().lower()
            top, best = 0.0, []
            for v in vals:
                m = SequenceMatcher(None, a, v.strip().lower())
                if m.real_quick_ratio() < RATIO or m.quick_ratio() < RATIO:
                    continue
                r = m.ratio()
                if r >= RATIO and r > top:
                    top, best = r, [v]
                elif r >= RATIO and r == top:
                    best.append(v)
            if len(best) == 1:
                return best[0], "similitud"
        return None, None

    def _lookup(self, conn, table, column, literal):
        value, status = super()._lookup(conn, table, column, literal)
        if status == "no_match" and self.level >= 1:
            v, kind = self._loose(conn, table, column, literal)
            if v is not None:
                self._current.append((f"{table}.{column}", literal, v, kind))
                return v, "replaced"
        return value, status

    def fix(self, sql: str):
        self._current = []
        new_sql, fixes = super().fix(sql)
        if self.level >= 4:
            new_sql = self._fix_like(new_sql)
        self.log[sql] = list(self._current)
        return new_sql, fixes

    def _fix_like(self, sql: str) -> str:
        try:
            tree = sqlglot.parse_one(_DQ.sub(lambda m: "'" + m.group(1).replace("'", "''") + "'", sql), read="sqlite")
        except sqlglot.errors.SqlglotError:
            return sql
        if tree is None:
            return sql
        changed = False
        try:
            conn = sqlite3.connect(f"file:{self.db_file}?mode=ro", uri=True)
            try:
                for node in list(tree.find_all(exp.Like)):
                    col, lit = node.this, node.expression
                    if not (isinstance(col, exp.Column) and isinstance(lit, exp.Literal) and lit.is_string):
                        continue
                    pat = str(lit.this)
                    inner = pat.strip("%")
                    if not inner.strip() or "%" in inner or "_" in inner:
                        continue
                    table = self._table(col)
                    if table is None:
                        continue
                    if conn.execute(
                        f"SELECT 1 FROM {_q(table)} WHERE {_q(col.name)} LIKE ? LIMIT 1", (pat,)
                    ).fetchone():
                        continue
                    v, _ = self._loose(conn, table, col.name, inner)
                    if v is not None:
                        head = pat[: len(pat) - len(pat.lstrip("%"))]
                        tail = pat[len(pat.rstrip("%")) :]
                        lit.replace(exp.Literal.string(head + v + tail))
                        self._current.append((f"{table}.{col.name}", pat, head + v + tail, "like"))
                        changed = True
            finally:
                conn.close()
        except (sqlite3.Error, OSError, ValueError, TypeError):
            return sql
        return tree.sql(dialect="sqlite") if changed else sql


def analyse(name: str, run_id: str, root: Path, cases_allowed: bool) -> dict:
    run = load(run_id)
    keys = sorted(run)
    metrics = OfficialMetrics(root)
    fixers: dict[tuple[int, str], LooseFixer] = {}
    fcache: dict[tuple[int, str, str], tuple] = {}
    scache: dict[tuple[str, str, str], int] = {}
    ecache: dict[tuple[str, str], object] = {}

    def fixer(level: int, db_id: str) -> LooseFixer:
        if (level, db_id) not in fixers:
            fixers[(level, db_id)] = LooseFixer(db_path(db_id, root), get_schema(db_id, root=root), level)
        return fixers[(level, db_id)]

    def fix(level: int, db_id: str, sql: str):
        if (level, db_id, sql) not in fcache:
            fcache[(level, db_id, sql)] = fixer(level, db_id).fix(sql) if sql.strip() else (sql, [])
        return fcache[(level, db_id, sql)]

    def score(db_id: str, sql: str, gold: str) -> int:
        if (db_id, sql, gold) not in scache:
            scache[(db_id, sql, gold)] = int(metrics.score_turn(db_id, sql, gold).ex) if sql.strip() else 0
        return scache[(db_id, sql, gold)]

    def run_sql(db_id: str, sql: str):
        if (db_id, sql) not in ecache:
            ecache[(db_id, sql)] = execute(db_path(db_id, root), sql)
        return ecache[(db_id, sql)]

    ex0 = {k: int(run[k].ex) for k in keys}
    agree = sum(score(run[k].db_id, run[k].output.sql or "", run[k].gold_sql) == ex0[k] for k in keys)
    out: dict = {"run_id": run_id, "turnos": len(keys), "comprobacion_pct": round(100 * agree / len(keys), 2)}
    assert agree / len(keys) >= 0.99, f"{name}: el SQL guardado no reproduce el EX guardado"

    def summary(ex1: dict, ref: dict, changed: int) -> dict:
        return {
            "delta_ex": {s: delta(ref, ex1, s) for s in ("t2", "t1", "todos")},
            "victorias": sum((ref[k], ex1[k]) == (0, 1) for k in keys),
            "perdidas": sum((ref[k], ex1[k]) == (1, 0) for k in keys),
            "turnos_con_sql_distinto": changed,
        }

    # ---------- value fixes ----------
    final_ex: dict[str, dict] = {}
    flow_ex: dict[str, dict] = {}
    out["valores"] = {}
    for i, lv in enumerate(LEVELS):
        exf, exw, ch_f, ch_w, kinds = dict(ex0), dict(ex0), 0, 0, Counter()
        for k in keys:
            rec = run[k]
            sql = rec.output.sql or ""
            new_sql, _ = fix(i, rec.db_id, sql)
            if new_sql != sql:
                ch_f += 1
                exf[k] = score(rec.db_id, new_sql, rec.gold_sql)
            kinds.update(e[3] for e in fixer(i, rec.db_id).log.get(sql, [])) if sql.strip() else None
            wsql, _, _ = replay(
                rec,
                lambda s, rec=rec, i=i: fix(i, rec.db_id, s)[0],
                lambda s, rec=rec: run_sql(rec.db_id, s),
                True,
                True,
            )
            if wsql != sql:
                ch_w += 1
                exw[k] = score(rec.db_id, wsql, rec.gold_sql)
        final_ex[lv], flow_ex[lv] = exf, exw
        entry = {
            "sql_final": summary(exf, ex0, ch_f),
            "flujo": summary(exw, ex0, ch_w),
            "sustituciones_flexibles_en_sql_final": dict(sorted(kinds.items())),
        }
        if i:
            entry["frente_a_V0"] = {
                "sql_final": summary(
                    exf,
                    final_ex["V0"],
                    sum(
                        (fix(i, run[k].db_id, run[k].output.sql or "")[0])
                        != (fix(0, run[k].db_id, run[k].output.sql or "")[0])
                        for k in keys
                    ),
                ),
                "flujo": summary(exw, flow_ex["V0"], sum(exw[k] != flow_ex["V0"][k] for k in keys)),
            }
            if cases_allowed:
                diff = [k for k in keys if exf[k] != final_ex["V0"][k]][:10]
                entry["casos"] = [
                    {"dialogo": k[0], "turno": k[1], "pregunta": run[k].input["question"], "efecto": "victoria" if exf[k] else "perdida",
                     "sustituciones": [f"{c}: '{a}' → '{b}' ({kind})" for c, a, b, kind in fixer(i, run[k].db_id).log.get(run[k].output.sql or "", [])]}
                    for k in diff
                ]  # fmt: skip
        out["valores"][lv] = entry

    # ---------- fallback rules (with V0) ----------
    calls0 = sum(len(run[k].output.llm_calls) for k in keys)
    tokens0 = sum(sum(c.input_tokens for c in run[k].output.llm_calls) for k in keys)
    out["respaldo"] = {}
    rule_ex: dict[str, dict] = {}
    for rname, (fb, rule) in RULES.items():
        ex1, paths, calls, tokens, changed = dict(ex0), Counter(), 0, 0, 0
        for k in keys:
            rec = run[k]
            sql, label, kept = replay(
                rec,
                lambda s, rec=rec: fix(0, rec.db_id, s)[0],
                lambda s, rec=rec: run_sql(rec.db_id, s),
                True,
                fb,
                fallback_rule=rule,
                has_unmatched=lambda s, rec=rec: any(f.status == "no_match" for f in fix(0, rec.db_id, s)[1]),
            )
            paths[label] += 1
            calls += kept
            tokens += sum(c.input_tokens for c in rec.output.llm_calls[:kept])
            if sql != (rec.output.sql or ""):
                changed += 1
                ex1[k] = score(rec.db_id, sql, rec.gold_sql)
        rule_ex[rname] = ex1
        entry = {
            **summary(ex1, ex0, changed),
            "caminos": dict(sorted(paths.items())),
            "llamadas_por_turno": round(calls / len(keys), 3),
            "tokens_entrada_frente_a_guardado_pct": round(100 * (tokens / tokens0 - 1), 2),
        }
        if rname != "R0":
            entry["frente_a_R0"] = summary(ex1, rule_ex["R0"], sum(ex1[k] != rule_ex["R0"][k] for k in keys))
        out["respaldo"][rname] = entry
    out["llamadas_guardadas_por_turno"] = round(calls0 / len(keys), 3)
    return out


def trust(parts: list[dict], g_e2: dict) -> dict:
    """parts: one summary per run (increments for V1-V4 and R1-R3); g_e2: the summary of the largest Ag+E2 run."""
    no_losses = all(p["perdidas"] == 0 for p in parts)
    ci = g_e2["delta_ex"]["t2"]["ci_low_pp"] > 0
    quarter = all(4 * p["perdidas"] <= p["victorias"] for p in parts)
    non_negative = all(p["delta_ex"]["t2"]["delta_pp"] >= 0 for p in parts)
    level = "alta" if no_losses and ci else ("media" if quarter and non_negative else "baja")
    return {
        "sin_perdidas": no_losses,
        "ic_inferior_g_e2_mayor_que_0": ci,
        "perdidas_hasta_un_cuarto_de_victorias": quarter,
        "delta_t2_no_negativo_en_las_cuatro": non_negative,
        "confianza": level,
    }


def markdown(d: dict) -> str:
    iv = lambda x: f"{x['delta_pp']:+.2f} ({x['ci_low_pp']:+.2f}; {x['ci_high_pp']:+.2f})"  # noqa: E731
    R = d["ejecuciones"]
    yn = lambda b: "sí" if b else "no"  # noqa: E731
    L = [
        "# Arreglos fuera de línea más allá de la búsqueda exacta de valores (análisis E, versión de Claude Code)",
        "",
        "Análisis *post hoc* y exploratorio, sin llamadas al modelo. `ag` y `base`: muestra de ajuste (SParC *train*, 780 turnos); `g_ag` y `g_e2`: "
        "R21 (CoSQL *train*, 3087 turnos; solo agregados). Umbrales fijados de antemano. IC del 95 % por *bootstrap* pareado por diálogo.",
        "",
        "- V0: búsqueda exacta (insensible a mayúsculas). V1: V0 + contención (único valor de la columna que contiene el literal o está contenido en él). "
        "V2: V0 + similitud (único mejor valor con razón de `difflib` ≥ 0,85). V3: V1 y luego V2. V4: V3 también en patrones `LIKE`.",
        "- R0: respaldo por cero filas como está. R1: sin respaldo por vacío. R2: respaldo, pero se conserva el primer intento si el SQL del esquema "
        "completo también queda vacío o falla. R3: respaldo solo si el primer intento tiene un literal que V0 no encontró. Todas sobre V0.",
        "",
        "## Confianza por arreglo (criterios fijados de antemano)",
        "",
        "| Arreglo | Medido frente a | Sin pérdidas en ninguna ejecución | IC inferior > 0 en `g_e2` | Pérdidas ≤ ¼ de victorias | ΔEX t ≥ 2 ≥ 0 en las cuatro | Confianza |",
        "|---|---|---|---|---|---|---|",
    ]
    for f, t in d["confianza"].items():
        L.append(
            f"| {f} | {t['referencia']} | {yn(t['sin_perdidas'])} | {yn(t['ic_inferior_g_e2_mayor_que_0'])} | {yn(t['perdidas_hasta_un_cuarto_de_victorias'])} | {yn(t['delta_t2_no_negativo_en_las_cuatro'])} | {t['confianza']} |"
        )
    L += [
        "",
        "## Arreglos de valores sobre el SQL final",
        "",
        "| Ejecución | Arreglo | ΔEX t ≥ 2 frente al guardado (IC) | Victorias / pérdidas | Frente a V0: ΔEX t ≥ 2 (IC) | Frente a V0: victorias / pérdidas | Sustituciones flexibles (contención / similitud / LIKE) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for n, x in R.items():
        for lv, e in x["valores"].items():
            f = e["sql_final"]
            v0 = e.get("frente_a_V0", {}).get("sql_final")
            k = e["sustituciones_flexibles_en_sql_final"]
            L.append(
                f"| {n} | {lv} | {iv(f['delta_ex']['t2'])} | {f['victorias']} / {f['perdidas']} | {iv(v0['delta_ex']['t2']) if v0 else '—'} | "
                f"{str(v0['victorias']) + ' / ' + str(v0['perdidas']) if v0 else '—'} | {k.get('contencion', 0)} / {k.get('similitud', 0)} / {k.get('like', 0)} |"
            )
    L += [
        "",
        "## Arreglos de valores en su punto del flujo",
        "",
        "| Ejecución | Arreglo | ΔEX t ≥ 2 frente al guardado (IC) | Victorias / pérdidas | Frente a V0: ΔEX t ≥ 2 (IC) | Frente a V0: victorias / pérdidas |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for n, x in R.items():
        for lv, e in x["valores"].items():
            f = e["flujo"]
            v0 = e.get("frente_a_V0", {}).get("flujo")
            L.append(
                f"| {n} | {lv} | {iv(f['delta_ex']['t2'])} | {f['victorias']} / {f['perdidas']} | {iv(v0['delta_ex']['t2']) if v0 else '—'} | {str(v0['victorias']) + ' / ' + str(v0['perdidas']) if v0 else '—'} |"
            )
    L += [
        "",
        "## Reglas del respaldo por cero filas (con V0)",
        "",
        "| Ejecución | Regla | ΔEX t ≥ 2 frente al guardado (IC) | Frente a R0: ΔEX t ≥ 2 (IC) | Frente a R0: victorias / pérdidas | Llamadas por turno | Tokens de entrada frente al guardado |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for n, x in R.items():
        for r, e in x["respaldo"].items():
            r0 = e.get("frente_a_R0")
            L.append(
                f"| {n} | {r} | {iv(e['delta_ex']['t2'])} | {iv(r0['delta_ex']['t2']) if r0 else '—'} | {str(r0['victorias']) + ' / ' + str(r0['perdidas']) if r0 else '—'} | {e['llamadas_por_turno']} | {e['tokens_entrada_frente_a_guardado_pct']:+.2f} % |"
            )
    for n, x in R.items():
        for lv, e in x["valores"].items():
            if e.get("casos"):
                L += ["", f"**Casos de `{n}`, {lv} frente a V0 (hasta 10).**", ""]
                L += [
                    f"- Diálogo {c['dialogo']}, turno {c['turno']} ({c['efecto']}): «{c['pregunta']}». {'; '.join(c['sustituciones'])}."
                    for c in e["casos"]
                ]
    L += [
        "",
        "## Límites",
        "",
        "- Los turnos posteriores conservan el historial de la ejecución original.",
        "- La contención ignora mayúsculas y todos los espacios; la similitud compara en minúsculas y sin espacios en los extremos.",
        "- En `ag` y `g_ag` no hay intento sobre subesquema: las reglas R1 a R3 no cambian nada.",
        "- La confianza de V1 a V4 se mide por su incremento sobre V0 en el SQL final; la de R1 a R3, por su incremento sobre R0 en el flujo.",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    data: dict = {"ejecuciones": {name: analyse(name, *args) for name, args in TARGETS.items()}}
    R = data["ejecuciones"]
    conf = {
        "V0": {
            "referencia": "ejecución guardada",
            **trust([R[n]["valores"]["V0"]["sql_final"] for n in R], R["g_e2"]["valores"]["V0"]["sql_final"]),
        }
    }
    for lv in LEVELS[1:]:
        conf[lv] = {
            "referencia": "V0",
            **trust(
                [R[n]["valores"][lv]["frente_a_V0"]["sql_final"] for n in R],
                R["g_e2"]["valores"][lv]["frente_a_V0"]["sql_final"],
            ),
        }
    conf["R0"] = {
        "referencia": "ejecución guardada",
        **trust([R[n]["respaldo"]["R0"] for n in R], R["g_e2"]["respaldo"]["R0"]),
    }
    for r in ("R1", "R2", "R3"):
        conf[r] = {
            "referencia": "R0",
            **trust([R[n]["respaldo"][r]["frente_a_R0"] for n in R], R["g_e2"]["respaldo"][r]["frente_a_R0"]),
        }
    data["confianza"] = conf
    dump("arreglos.json", data)
    (OUT / "arreglos.md").write_text(markdown(data))
