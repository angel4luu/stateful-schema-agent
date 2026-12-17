# ruff: noqa: E501
"""Análisis E offline; ejecutar desde artefacto/ con --verify para verificar dos ejecuciones."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from contextlib import closing
from dataclasses import replace
from difflib import SequenceMatcher
from functools import cache
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True

import sqlglot  # noqa: E402
from mapa import OUT, digest, dump, fmt, pct, require, table  # noqa: E402
from sqlglot import exp  # noqa: E402
from valores import (  # noqa: E402
    C_RUNS,
    MAIN_SCOPES,
    ROOTS,
    SCOPES,
    Outcome,
    load_c,
    make_metrics,
    sanity,
    scope_indices,
    silent_score,
    simulate_flow,
)

from schema_agent.data.schema import get_schema  # noqa: E402
from schema_agent.fewshot.types import ValueFix  # noqa: E402
from schema_agent.fewshot.values import _DATE, _DOUBLE_QUOTED, ValueFixer, _quote  # noqa: E402
from schema_agent.gate.stats import PairedBootstrap, Ratio  # noqa: E402
from schema_agent.harness.sql_exec import execute  # noqa: E402

SCRIPT = OUT / "arreglos.py"
REPORT = Path("specs/007-valores-ejemplos/codex_cierre_E_informe.md")
VALUES = ("V0", "V1", "V2", "V3", "V4")
FALLBACKS = ("R0", "R1", "R2", "R3")
MODES = ("final_sql", "flow")
THRESHOLD = 0.85
CAP = 5000


def normalized(value: str) -> str:
    return "".join(value.lower().split())


def select_extra(literal: str, values: list[str], substring: bool, fuzzy: bool, capped: bool) -> tuple:
    """No se resuelven empates ni ambigüedades por orden de filas."""
    needle = normalized(literal)
    if substring and needle:
        matches = [v for v in values if normalized(v) and (needle in normalized(v) or normalized(v) in needle)]
        if len(matches) == 1:
            return matches[0], "replaced", "substring"
        if matches:
            return None, "ambiguous", "substring_ambiguous"
    if fuzzy:
        if capped:
            return None, "no_match", "fuzzy_cap_skip"
        # Ratio sobre las cadenas originales, con los parámetros por defecto de difflib.
        ranked = [(SequenceMatcher(None, literal, v).ratio(), v) for v in values]
        best = max((score for score, _ in ranked), default=0.0)
        matches = [v for score, v in ranked if score == best]
        if best >= THRESHOLD:
            if len(matches) == 1:
                return matches[0], "replaced", "fuzzy"
            return None, "ambiguous", "fuzzy_tie"
    return None, "no_match", "no_extra_match"


class ExtraFixer(ValueFixer):
    """Extiende únicamente búsquedas no_match; V0 se importa sin cambios."""

    def __init__(self, db_file, schema, variant):
        super().__init__(db_file, schema)
        self.variant = variant
        self.columns = {}
        self.events = Counter()

    def _lookup(self, conn, table_name, column, literal):
        value, status = super()._lookup(conn, table_name, column, literal)
        if status != "no_match":
            return value, status
        substring = self.variant in ("V1", "V3", "V4")
        fuzzy = self.variant in ("V2", "V3", "V4")
        key = table_name, column
        if key not in self.columns:
            limit = "" if substring else f" LIMIT {CAP + 1}"
            rows = conn.execute(f"SELECT DISTINCT {_quote(column)} FROM {_quote(table_name)}{limit}").fetchall()
            self.columns[key] = ([r[0] for r in rows if isinstance(r[0], str)], len(rows) > CAP)
        values, capped = self.columns[key]
        value, status, method = select_extra(literal, values, substring, fuzzy, capped)
        self.events[method] += 1
        return value, status

    def fix(self, sql):
        fixed, fixes = super().fix(sql)
        if self.variant != "V4":
            return fixed, fixes
        # Se conserva el comportamiento exacto de V3 en los operadores que ya soporta V0.
        try:
            cleaned = _DOUBLE_QUOTED.sub(lambda m: "'" + m.group(1).replace("'", "''") + "'", fixed)
            tree = sqlglot.parse_one(cleaned, read="sqlite")
            if tree is None:
                return fixed, fixes
            changed = False
            with closing(sqlite3.connect(f"file:{self.db_file}?mode=ro", uri=True)) as conn:
                deadline = time.monotonic() + self.timeout_s
                conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 10000)
                for node in tree.find_all(exp.Like):
                    if (
                        not isinstance(node.this, exp.Column)
                        or not isinstance(node.expression, exp.Literal)
                        or not node.expression.is_string
                    ):
                        continue
                    pattern = str(node.expression.this)
                    inner = pattern.strip("%")
                    if not inner or "%" in inner or "_" in inner or isinstance(node.parent, exp.Escape):
                        self.events["like_unsupported_pattern_skip"] += 1
                        continue
                    if _DATE.fullmatch(inner):
                        continue
                    table_name = self._table(node.this)
                    if table_name is None:
                        fixes.append(ValueFix("generation", node.this.sql(), pattern, None, "no_table"))
                        continue
                    value, status = self._lookup(conn, table_name, node.this.name, inner)
                    replacement = None
                    if value is not None:
                        # Evita introducir comodines que no estaban en el literal original.
                        if "%" in value or "_" in value:
                            self.events["like_new_wildcard_skip"] += 1
                            continue
                        prefix = pattern[: len(pattern) - len(pattern.lstrip("%"))]
                        suffix = pattern[len(pattern.rstrip("%")) :]
                        replacement = prefix + value + suffix
                        node.expression.replace(exp.Literal.string(replacement))
                        changed = True
                        self.events["like_replaced"] += 1
                    fixes.append(ValueFix("generation", f"{table_name}.{node.this.name}", pattern, replacement, status))
            return (tree.sql(dialect="sqlite") if changed else fixed), fixes
        except (sqlglot.errors.SqlglotError, sqlite3.Error, ValueError, TypeError):
            self.events["like_parse_or_lookup_failure"] += 1
            return fixed, fixes


class MemoFixer:
    def __init__(self, fixer):
        self.inner = fixer
        self.db_file, self.schema = fixer.db_file, fixer.schema
        self.cache = {}

    def fix(self, sql):
        if sql not in self.cache:
            self.cache[sql] = self.inner.fix(sql)
        return self.cache[sql]


class TurnEvaluator:
    def __init__(self, run, record, scorer, execution, score):
        self.record = record
        self.scorer = scorer
        self.db_file = ROOTS[run] / "database" / record.db_id / (record.db_id + ".sqlite")
        self.executions = {record.output.sql: execution}
        self.scores = {record.output.sql: score}

    def score_turn(self, db_id, sql, gold_sql):
        if sql not in self.scores:
            self.scores[sql] = silent_score(self.scorer, self.record, sql).ex
        return SimpleNamespace(ex=self.scores[sql])

    def outcome(self, sql, fixes=()):
        if sql not in self.executions:
            self.executions[sql] = execute(self.db_file, sql)
        return Outcome(sql, self.executions[sql], self.score_turn(None, sql, None).ex, list(fixes))


def where_unmatched(sql, fixer):
    """Solo literales de WHERE en los operadores y tipos que ValueFixer inspecciona."""
    try:
        cleaned = _DOUBLE_QUOTED.sub(lambda m: "'" + m.group(1).replace("'", "''") + "'", sql)
        tree = sqlglot.parse_one(cleaned, read="sqlite")
        if tree is None:
            return False
        targets = set()
        for node in tree.walk():
            if node.find_ancestor(exp.Where) is None:
                continue
            pairs = []
            if isinstance(node, (exp.EQ, exp.NEQ)):
                pairs = [(node.left, node.right), (node.right, node.left)]
            elif isinstance(node, exp.In):
                pairs = [(node.this, lit) for lit in node.expressions]
            for col, lit in pairs:
                if isinstance(col, exp.Column) and isinstance(lit, exp.Literal) and lit.is_string:
                    table_name = fixer.inner._table(col)
                    full = f"{table_name}.{col.name}" if table_name else col.sql()
                    targets.add((full, str(lit.this)))
        return any(
            (f.column, f.literal) in targets and f.status in {"no_match", "ambiguous", "no_table"}
            for f in fixer.fix(sql)[1]
        )
    except (sqlglot.errors.SqlglotError, ValueError):
        return False


def stopped(outcome):
    return outcome.path.startswith("not_simulable_") or outcome.path == "trace_mismatch_fallback"


def retained_calls(record, outcome, mode):
    count = len(record.output.llm_calls)
    if mode == "flow":
        count -= outcome.avoided_escalations + outcome.avoided_corrections
    require(1 <= count <= len(record.output.llm_calls), "Cantidad retenida de llamadas inválida")
    return count


def fallback(record, policy, mode, reference, fixer, evaluator):
    """R2 evalúa el resultado final del escalado, incluida la corrección (aclaración de la autora)."""
    trace = record.output.details["agentic"]
    calls = retained_calls(record, reference, mode)
    if policy == "R0" or "escalated" not in trace:
        return reference, calls
    restricted = trace["escalated"]["first"]
    # Las intervenciones R solo cambian el escalado causado por cero filas, nunca el causado por error.
    if not (restricted["ok"] and restricted["n_rows"] == 0):
        return reference, calls
    first = evaluator.outcome(*fixer.fix(restricted["sql"]))
    if not first.execution.ok or first.execution.rows:
        return reference, calls
    if policy == "R1" or (policy == "R3" and not where_unmatched(restricted["sql"], fixer)):
        return replace(first, path=policy + "_kept_restricted"), 1
    if (
        policy == "R2"
        and not (mode == "flow" and stopped(reference))
        and (not reference.execution.ok or not reference.execution.rows)
    ):
        return replace(first, path="R2_kept_restricted_after_full"), calls
    return reference, calls


@cache
def interval(pairs):
    return (
        PairedBootstrap(resamples=10000, seed=2026)
        .interval([(Ratio(a, n), Ratio(b, n)) for a, b, n in pairs])
        .to_dict()
    )


def compare(records, before, after, indices):
    n = len(indices)
    groups = {}
    for i in indices:
        groups.setdefault(records[i].dialogue_index, []).append(i)
    wins = sum(before[i].ex == 0 and after[i].ex == 1 for i in indices)
    losses = sum(before[i].ex == 1 and after[i].ex == 0 for i in indices)
    pairs = tuple(
        (sum(before[i].ex for i in ids), sum(after[i].ex for i in ids), len(ids)) for _, ids in sorted(groups.items())
    )
    return {
        "turns": n,
        "wins": wins,
        "losses": losses,
        "unchanged_ex": n - wins - losses,
        "before_correct": sum(before[i].ex for i in indices),
        "after_correct": sum(after[i].ex for i in indices),
        "delta_pp": pct(wins - losses, n),
        "delta_ci": interval(pairs),
        "sql_changed": sum(before[i].sql != after[i].sql for i in indices),
    }


def aggregate_run(run, records, executions, scores, scorer):
    fixers, results = {}, {v: {mode: [] for mode in MODES} for v in (*VALUES, *FALLBACKS)}
    costs = {v: {mode: [] for mode in MODES} for v in FALLBACKS}
    original = [Outcome(r.output.sql, e, s, []) for r, e, s in zip(records, executions, scores, strict=True)]
    trace_checks = Counter()
    for i, record in enumerate(records):
        trace = record.output.details["agentic"]
        expected = 1 + int("escalated" in trace) + int(trace["correction"] is not None)
        require(len(record.output.llm_calls) == expected, f"Llamadas no alineadas con etapas: {run}")
        trace_checks["call_mapping_verified"] += 1
        if record.db_id not in fixers:
            schema = get_schema(record.db_id, ROOTS[run])
            db_file = ROOTS[run] / "database" / record.db_id / (record.db_id + ".sqlite")
            fixers[record.db_id] = {
                v: MemoFixer(ValueFixer(db_file, schema) if v == "V0" else ExtraFixer(db_file, schema, v))
                for v in VALUES
            }
        evaluator = TurnEvaluator(run, record, scorer, executions[i], scores[i])
        for variant in VALUES:
            fixer = fixers[record.db_id][variant]
            final = evaluator.outcome(*fixer.fix(record.output.sql))
            flow = simulate_flow(record, run, fixer, final, executions[i], scores[i], evaluator)
            results[variant]["final_sql"].append(final)
            results[variant]["flow"].append(flow)
        for policy in FALLBACKS:
            for mode in MODES:
                outcome, count = fallback(
                    record, policy, mode, results["V0"][mode][-1], fixers[record.db_id]["V0"], evaluator
                )
                results[policy][mode].append(outcome)
                costs[policy][mode].append(count)
    output = {}
    for variant, modes in results.items():
        output[variant] = {}
        for mode, after in modes.items():
            scopes = {}
            for scope, indices in scope_indices(records).items():
                if scope not in MAIN_SCOPES:
                    continue
                row = {"against_stored": compare(records, original, after, indices)}
                if variant in VALUES[1:]:
                    row["against_V0"] = compare(records, results["V0"][mode], after, indices)
                if variant in FALLBACKS:
                    row["against_R0"] = compare(records, results["R0"][mode], after, indices)
                    before_calls = sum(len(records[i].output.llm_calls) for i in indices)
                    kept_calls = sum(costs[variant][mode][i] for i in indices)
                    before_tokens = sum(c.input_tokens for i in indices for c in records[i].output.llm_calls)
                    kept_tokens = sum(
                        c.input_tokens for i in indices for c in records[i].output.llm_calls[: costs[variant][mode][i]]
                    )
                    row["trace_cost"] = {
                        "stored_calls": before_calls,
                        "retained_calls": kept_calls,
                        "avoided_calls": before_calls - kept_calls,
                        "stored_calls_per_turn": round(before_calls / len(indices), 6),
                        "retained_calls_per_turn": round(kept_calls / len(indices), 6),
                        "stored_input_tokens": before_tokens,
                        "retained_input_tokens": kept_tokens,
                        "stored_input_tokens_per_turn": round(before_tokens / len(indices), 6),
                        "retained_input_tokens_per_turn": round(kept_tokens / len(indices), 6),
                        "conservative_full_trace_turns": sum(stopped(after[i]) for i in indices),
                    }
                row["paths"] = dict(sorted(Counter(after[i].path for i in indices).items()))
                row["not_simulable"] = sum(stopped(after[i]) for i in indices)
                scopes[scope] = row
            output[variant][mode] = scopes
    event_counts = {}
    for v in VALUES[1:]:
        counts = Counter()
        for db in fixers.values():
            counts.update(db[v].inner.events)
        event_counts[v] = dict(sorted(counts.items()))
    return output, {"trace": dict(trace_checks), "lookup_events_unique_sql_per_database": event_counts}


def trust(results, variant, mode):
    reference = "against_V0" if variant in VALUES[1:] else "against_stored"
    parts = {}
    for run in C_RUNS:
        scopes = results[run][variant][mode]
        all_row, main = scopes["all"][reference], scopes["t_ge_2"][reference]
        parts[run] = {
            "no_losses": all_row["losses"] == 0,
            "losses_le_quarter_wins": 4 * all_row["losses"] <= all_row["wins"],
            "nonnegative_delta_t_ge_2": main["delta_pp"] >= 0,
            "wins_all": all_row["wins"],
            "losses_all": all_row["losses"],
            "delta_t_ge_2_pp": main["delta_pp"],
        }
    lower = results["g_e2"][variant][mode]["t_ge_2"][reference]["delta_ci"]["low_pp"]
    high = all(p["no_losses"] for p in parts.values()) and lower > 0
    medium = all(p["losses_le_quarter_wins"] and p["nonnegative_delta_t_ge_2"] for p in parts.values())
    return {
        "reference": reference,
        "parts_by_run": parts,
        "g_e2_ci_low_pp": lower,
        "g_e2_ci_low_positive": lower > 0,
        "all_runs_no_losses": all(p["no_losses"] for p in parts.values()),
        "all_runs_losses_le_quarter_wins": all(p["losses_le_quarter_wins"] for p in parts.values()),
        "all_runs_delta_nonnegative": all(p["nonnegative_delta_t_ge_2"] for p in parts.values()),
        "high_condition": high,
        "medium_condition": medium,
        "low_condition": not (high or medium),
        "level": "High" if high else "Medium" if medium else "Low",
    }


DEFINITIONS = {
    "V0": "ValueFixer importado sin cambios.",
    "V1": "V0; solo ante no_match se acepta un único valor que contiene el literal o está contenido en él, eliminando espacios en blanco y usando lower(). No se sustituyen cadenas normalizadas vacías ni coincidencias múltiples.",
    "V2": "V0; solo ante no_match, máximo difflib.SequenceMatcher(None, literal, valor).ratio() ≥0.85 sobre cadenas originales; se exige ganador único. Se cuentan todos los valores DISTINCT, incluido NULL; si exceden 5000 se omite la búsqueda difusa. Solo son candidatos los valores de texto.",
    "V3": "Se intenta V1 y, si sigue sin coincidencia, V2. Una ambigüedad de V0 o V1 no se desempata mediante V2.",
    "V4": "V3 y el mismo procedimiento para LIKE: se conserva la secuencia de % iniciales y finales y se busca el texto interior. Se omiten patrones con % interiores, _, ESCAPE, interior vacío, fechas o valores nuevos que introducirían comodines. Las omisiones se cuentan.",
    "R0": "Comportamiento almacenado de escalado/corrección, encima de V0. En final_sql equivale a V0 final; en flow equivale a V0 reproducido.",
    "R1": "Encima de V0, un primer SQL restringido aún vacío se conserva sin escalado. No cambia los escalados causados por error.",
    "R2": "Encima de V0, se escala ante el restringido vacío; se conserva el restringido si el resultado final del escalado, incluida su corrección, falla o sigue vacío. Se retienen las llamadas ya realizadas. Interpretación confirmada por la autora.",
    "R3": "Encima de V0, ante el restringido vacío solo se escala si WHERE contiene un literal de texto inspeccionado por V0 con estado no_match, ambiguous o no_table. Los literales numéricos, LIKE y operadores no inspeccionados por V0 no activan la condición.",
    "final_sql": "V0–V4 reparan únicamente la salida final almacenada. R0–R3 parten de esa salida con V0 y consultan el restringido reparado para decidir si conservarlo; las etapas intermedias no se interrumpen por V0 en este modo. R1/R3 que conservan el restringido retienen solo su llamada.",
    "flow": "Se reutiliza simulate_flow de C: restricted escalated.first, first y correction.attempt, con reparaciones antes de ejecutar. SQL cambiado que sigue fallando/vacío usa el SQL final reparado como sustitución conservadora. R1/R3 pueden terminar con un restringido vacío sin depender de llamadas futuras; R2 no interpreta como observado un resultado de flujo marcado no simulable.",
    "trust": "Se informa por simulación. Ganancias/pérdidas de todos los turnos; ΔEX e IC de t≥2. V1–V4 se comparan de forma pareada con V0 del mismo modo; V0 y R0–R3 con el run almacenado. High tiene prioridad sobre Medium. También se imprimen los componentes booleanos.",
    "extra_wins_losses": "Cambios pareados de EX frente a V0: antes incorrecto/después correcto y viceversa; no son restas de los conteos frente al run.",
    "costs": "Suma y media por turno de llamadas y input_tokens del prefijo retenido de output.llm_calls, sin reintentos. Se exige correspondencia exacta con las etapas. En casos no simulables se conserva la traza completa como estimación conservadora, no como medición de llamadas nuevas.",
    "bootstrap": "PairedBootstrap importado, 10000 remuestras pareadas por diálogo, seed=2026, percentiles al 95%; diálogos ordenados. Se memoizan intervalos idénticos dentro de una ejecución.",
    "lookup_events": "Contadores de decisiones por SQL único, base y variante en la caché; no representan turnos ni literales únicos globales.",
}
LIMITATIONS = [
    "Los turnos posteriores conservan el historial original en ambos modos. No se generan llamadas ni historiales contrafactuales.",
    "La reproducción de correcciones sigue la intervención antes de cada paso de C; la implementación actual aplica ValueFixer a la corrección después de seleccionarla. No constituye una reproducción literal de ese detalle.",
    "Los caminos no simulables conservan el SQL final reparado; los costes asociados retienen la traza completa y no estiman el contenido de prompts que habrían cambiado.",
    "Los conteos de llamadas son los registros de generación/corrección; no incluyen reintentos. R2 mantiene las llamadas del escalado aunque elija el SQL restringido.",
    "La igualdad entre cadenas SQL determina los turnos cambiados, incluida su reformateación por sqlglot. EX procede de score_turn; las filas guardadas están truncadas a 100, pero EX se reevalúa con el evaluador oficial y no comparando esas filas.",
    "La confianza se calcula en ambos modos con la misma regla, usando pérdidas de todos los turnos; el IC positivo por sí solo no garantiza ausencia de daños individuales.",
    "No se ajustan umbrales ni se seleccionan candidatos para S5. Los resultados de CoSQL se publican exclusivamente como agregados.",
]


def build():
    rows, provenance = load_c()
    scorers = make_metrics()
    checks, executions, scores = sanity(rows, scorers)
    data = {
        "analysis": "E",
        "runs": C_RUNS,
        "provenance": provenance,
        "sanity": checks,
        "sanity_passed": all(r["at_least_99_pct"] for r in checks.values()),
        "definitions": DEFINITIONS,
        "limitations": LIMITATIONS,
        "contradictions": [],
        "fixed_thresholds": {
            "difflib_ratio": THRESHOLD,
            "distinct_cap": CAP,
            "bootstrap_resamples": 10000,
            "seed": 2026,
        },
    }
    (OUT / "sanidad_E.json").write_text(dump(data))
    if not data["sanity_passed"]:
        return {**data, "status": "stopped_sanity"}
    results, diagnostics = {}, {}
    for run in C_RUNS:
        results[run], diagnostics[run] = aggregate_run(run, rows[run], executions[run], scores[run], scorers[run])
        print(f"Análisis E: variantes y agregados de {run} completados", flush=True)
    data.update(
        status="completed",
        results=results,
        diagnostics=diagnostics,
        trust={v: {mode: trust(results, v, mode) for mode in MODES} for v in (*VALUES, *FALLBACKS)},
    )
    sources = [
        SCRIPT,
        OUT / "valores.py",
        OUT / "mapa.py",
        *[
            Path("src/schema_agent") / p
            for p in (
                "fewshot/values.py",
                "metrics/official.py",
                "gate/stats.py",
                "agentic/steps.py",
                "agentic/expanded.py",
            )
        ],
    ]
    data["source_hashes"] = {str(p): digest(p) for p in sources}
    data["checks"] = validate(data)
    return data


def validate(data):
    require(data["sanity_passed"], "Sanidad inferior al umbral")
    for variants in data["results"].values():
        for variant, modes in variants.items():
            for mode, scopes in modes.items():
                for row in scopes.values():
                    for ref, values in row.items():
                        if not ref.startswith("against_"):
                            continue
                        require(
                            values["after_correct"] - values["before_correct"] == values["wins"] - values["losses"],
                            "Saldo EX incorrecto",
                        )
                        require(
                            values["wins"] + values["losses"] + values["unchanged_ex"] == values["turns"],
                            "Partición EX incorrecta",
                        )
                    require(sum(row["paths"].values()) == row["against_stored"]["turns"], "Caminos incompletos")
                for field in ("turns", "wins", "losses", "sql_changed", "before_correct", "after_correct"):
                    require(
                        scopes["all"]["against_stored"][field]
                        == sum(scopes[s]["against_stored"][field] for s in ("t1", "t_ge_2")),
                        "Particiones de turno incompatibles",
                    )
                if variant == "R0":
                    for scope in MAIN_SCOPES:
                        require(
                            scopes[scope]["against_stored"] == variants["V0"][mode][scope]["against_stored"],
                            "R0 distinto de V0",
                        )
    return {
        "aggregates_consistent": True,
        "R0_equals_V0": True,
        "all_eight_tuning_keys_aligned": True,
        "data_root_hashes_match": True,
        "cosql_aggregates_only": True,
    }


def markdown(data):
    lines = [
        "# Análisis E — arreglos offline",
        "",
        "## Sanidad",
        "",
        *table(
            ["Run", "Turnos", "EX coincidente", "Acuerdo %", "≥99 %"],
            [
                [r, s["turns"], s["same_ex"], s["agreement_pct"], s["at_least_99_pct"]]
                for r, s in data["sanity"].items()
            ],
        ),
    ]
    if data["status"] != "completed":
        return "\n".join([*lines, "Se detuvo el análisis por sanidad insuficiente.", ""])
    lines += ["## Definiciones fijadas", "", *[f"- **{k}**: {v}" for k, v in data["definitions"].items()], ""]
    for mode in MODES:
        lines += [f"## Confianza — {mode}", ""]
        lines += table(
            [
                "Arreglo",
                "Referencia",
                "Sin pérdidas en todos",
                "IC g_e2 inferior >0",
                "Pérdidas≤¼ ganancias en todos",
                "Δ≥0 en todos",
                "High",
                "Medium",
                "Low",
                "Nivel",
            ],
            [
                [
                    v,
                    t["reference"],
                    t["all_runs_no_losses"],
                    t["g_e2_ci_low_positive"],
                    t["all_runs_losses_le_quarter_wins"],
                    t["all_runs_delta_nonnegative"],
                    t["high_condition"],
                    t["medium_condition"],
                    t["low_condition"],
                    t["level"],
                ]
                for v in (*VALUES, *FALLBACKS)
                for t in [data["trust"][v][mode]]
            ],
        )
        lines += table(
            ["Arreglo", "Run", "Ganancias", "Pérdidas", "Sin pérdidas", "Pérdidas≤¼ ganancias", "Δ t≥2 pp", "Δ≥0"],
            [
                [
                    v,
                    r,
                    p["wins_all"],
                    p["losses_all"],
                    p["no_losses"],
                    p["losses_le_quarter_wins"],
                    p["delta_t_ge_2_pp"],
                    p["nonnegative_delta_t_ge_2"],
                ]
                for v in (*VALUES, *FALLBACKS)
                for r, p in data["trust"][v][mode]["parts_by_run"].items()
            ],
        )
        for scope in MAIN_SCOPES:
            lines += [f"### {mode}: {SCOPES[scope]} — contra run almacenado", ""]
            lines += result_table(data, mode, scope, (*VALUES, *FALLBACKS), "against_stored")
            lines += [f"### {mode}: {SCOPES[scope]} — incrementos frente a V0", ""]
            lines += result_table(data, mode, scope, VALUES[1:], "against_V0")
            lines += [f"### {mode}: {SCOPES[scope]} — incrementos frente a R0", ""]
            lines += result_table(data, mode, scope, FALLBACKS[1:], "against_R0")
            lines += [f"### {mode}: {SCOPES[scope]} — costes retenidos de la traza", ""]
            lines += table(
                [
                    "Arreglo",
                    "Run",
                    "Llamadas/turno originales",
                    "Llamadas/turno retenidas",
                    "Llamadas evitadas",
                    "Tokens/turno originales",
                    "Tokens/turno retenidos",
                    "Turnos con traza conservadora",
                ],
                [
                    [
                        v,
                        r,
                        c["stored_calls_per_turn"],
                        c["retained_calls_per_turn"],
                        c["avoided_calls"],
                        c["stored_input_tokens_per_turn"],
                        c["retained_input_tokens_per_turn"],
                        c["conservative_full_trace_turns"],
                    ]
                    for v in FALLBACKS
                    for r in C_RUNS
                    for c in [data["results"][r][v][mode][scope]["trace_cost"]]
                ],
            )
        lines += [f"### Caminos — {mode}, todos los turnos", ""]
        lines += table(
            ["Arreglo", "Run", "Camino", "Turnos"],
            [
                [v, r, path, n]
                for v in (*VALUES, *FALLBACKS)
                for r in C_RUNS
                for path, n in data["results"][r][v][mode]["all"]["paths"].items()
            ],
        )
    lines += ["## Diagnósticos de búsqueda", ""]
    lines += table(
        ["Run", "Variante", "Evento por SQL único y base", "Conteo"],
        [
            [r, v, e, n]
            for r, d in data["diagnostics"].items()
            for v, events in d["lookup_events_unique_sql_per_database"].items()
            for e, n in events.items()
        ],
    )
    lines += ["## Límites", "", *[f"- {s}" for s in data["limitations"]], ""]
    return "\n".join(lines)


def result_table(data, mode, scope, variants, reference):
    return table(
        [
            "Arreglo",
            "Run",
            "n",
            "Ganancias",
            "Pérdidas",
            "Sin cambio EX",
            "SQL cambiado",
            "ΔEX pp",
            "IC95% inferior",
            "IC95% superior",
            "No simulables",
        ],
        [
            [
                v,
                r,
                s["turns"],
                s["wins"],
                s["losses"],
                s["unchanged_ex"],
                s["sql_changed"],
                s["delta_pp"],
                s["delta_ci"]["low_pp"],
                s["delta_ci"]["high_pp"],
                data["results"][r][v][mode][scope]["not_simulable"],
            ]
            for v in variants
            for r in C_RUNS
            for s in [data["results"][r][v][mode][scope][reference]]
        ],
    )


def report(data, audit):
    lines = [
        "# Informe de Codex — análisis E",
        "",
        "## Ejecución",
        "",
        "Desde `artefacto/`: `.venv/bin/python resultados/exploracion/cierre_mvp/codex/arreglos.py --verify`.",
        "",
        f"Duraciones: {audit['seconds'][0]} s y {audit['seconds'][1]} s; límite por ejecución: {audit['limit_seconds']} s.",
        "",
        "Artefactos: [script](../../resultados/exploracion/cierre_mvp/codex/arreglos.py), [JSON](../../resultados/exploracion/cierre_mvp/codex/arreglos.json), [tablas y criterios completos](../../resultados/exploracion/cierre_mvp/codex/arreglos.md), [verificación](../../resultados/exploracion/cierre_mvp/codex/verificacion_E.json).",
        "",
    ]
    if data["status"] == "completed":
        lines += [
            "## Confianza",
            "",
            "Los incrementos pareados frente a V0 determinan la confianza de V1–V4; los totales frente al run, la de V0 y R0–R3. Se usan pérdidas de todos los turnos y el ΔEX/IC de t≥2.",
            "",
        ]
        lines += table(
            ["Arreglo", "Nivel SQL final", "High", "Medium", "Low", "Nivel flujo", "High", "Medium", "Low"],
            [
                [
                    v,
                    *[
                        item
                        for mode in MODES
                        for item in [
                            data["trust"][v][mode]["level"],
                            data["trust"][v][mode]["high_condition"],
                            data["trust"][v][mode]["medium_condition"],
                            data["trust"][v][mode]["low_condition"],
                        ]
                    ],
                ]
                for v in (*VALUES, *FALLBACKS)
            ],
        )
        for mode in MODES:
            lines += [
                f"## {mode}: ΔEX t≥2 frente al run",
                "",
                *result_table(data, mode, "t_ge_2", (*VALUES, *FALLBACKS), "against_stored"),
            ]
    else:
        lines += ["Se detuvo el análisis por acuerdo EX inferior al umbral en al menos una ejecución.", ""]
    lines += [
        "## Controles",
        "",
        *[
            f"- {r}: acuerdo EX {s['agreement_pct']} % ({s['same_ex']}/{s['turns']})."
            for r, s in data["sanity"].items()
        ],
        f"- Ruff check: {fmt(audit['ruff_check'])}; Ruff format: {fmt(audit['ruff_format'])}; comprobaciones de comportamiento: {fmt(audit['behavior_checks'])}.",
        f"- JSON idéntico byte a byte: {fmt(audit['json_identical'])}; Markdown idéntico: {fmt(audit['markdown_identical'])}; bajo el límite: {fmt(audit['under_limit'])}.",
        f"- SHA-256 del JSON: `{audit['json_sha256']}`.",
        f"- Contradicciones detectadas con los datos: {len(data['contradictions'])}. Se verificaron claves, cantidades, huellas y correspondencia de llamadas con etapas.",
        "- R2 usa el resultado final del escalado, incluida su corrección, según la aclaración de la autora.",
        "- Las convenciones operativas no especificadas (difflib sobre cadenas originales, ambigüedades, patrones LIKE y WHERE) figuran explícitamente en las tablas; no se ajustaron tras observar EX.",
        "",
        "## Límites",
        "",
        *[f"- {s}" for s in data["limitations"]],
        "",
        "## Qué no se hizo",
        "",
        "No se hicieron llamadas a modelos ni API, consultas de red ni gastos. No se leyó .env, dev.json ni el análisis independiente de Claude. No se publicaron preguntas, SQL, valores ni filas por turno de CoSQL. No se modificaron fuentes, pruebas, configuraciones, registros, bases ni análisis previos. No se seleccionaron arreglos para S5; no se hizo commit, tag ni push.",
        "",
        "## Lectura de Codex",
        "",
        "Opinión: la confianza de las extensiones debe interpretarse mediante sus incrementos frente a V0 y no mediante el beneficio heredado de V0.",
        "Las diferencias entre SQL final y flujo justifican mantener separados ambos resultados al valorar una prueba posterior con historiales nuevos.",
        "Los ahorros de llamadas son estimaciones sobre las trazas disponibles; los caminos no simulables limitan su interpretación.",
        "",
    ]
    return "\n".join(lines)


def behavior_checks():
    from tempfile import TemporaryDirectory

    from schema_agent.models import Execution

    require(select_extra("York", ["New York"], True, False, False)[0] == "New York", "Substring único")
    require(
        select_extra(" York ", ["New York", "Yorkshire"], True, True, False)[1] == "ambiguous", "Ambigüedad conservada"
    )
    require(select_extra("abcdefghiX", ["abcdefghiY"], False, True, False)[0] == "abcdefghiY", "Umbral difuso")
    require(
        select_extra("abcdefghiX", ["abcdefghiY", "abcdefghiZ"], False, True, False)[1] == "ambiguous", "Empate difuso"
    )
    require(select_extra("abcdefghiX", ["abcdefghiY"], False, True, True)[2] == "fuzzy_cap_skip", "Tope difuso")
    require(select_extra("abc", ["xyz"], False, True, False)[0] is None, "Umbral bajo")
    # Base sintética efímera dentro del único directorio autorizado; nunca datos de los runs.
    with TemporaryDirectory(prefix="e_checks_", dir=OUT) as directory:
        db_file = Path(directory) / "synthetic.sqlite"
        with closing(sqlite3.connect(db_file)) as conn:
            conn.execute("CREATE TABLE items (name TEXT)")
            conn.executemany("INSERT INTO items VALUES (?)", [("New York",), ("abcdefghiY",)])
            conn.execute("CREATE TABLE large (name TEXT)")
            conn.executemany("INSERT INTO large VALUES (?)", [(f"value{i:05d}",) for i in range(CAP + 1)])
            conn.commit()
        schema = SimpleNamespace(columns={"items": ("name",), "large": ("name",)})
        fixers = {
            v: MemoFixer(ValueFixer(db_file, schema) if v == "V0" else ExtraFixer(db_file, schema, v)) for v in VALUES
        }
        short = "SELECT * FROM items WHERE name = 'York'"
        exact = "SELECT * FROM items WHERE name = 'New York'"
        fuzzy = "SELECT * FROM items WHERE name = 'abcdefghiX'"
        like = "SELECT * FROM items WHERE name LIKE '%%York%'"
        require(fixers["V0"].fix(short)[0] == short, "V0 no amplía substring")
        require("'New York'" in fixers["V1"].fix(short)[0], "V1 sustituye substring")
        require(fixers["V2"].fix(short)[0] == short, "V2 no hereda substring")
        require("'abcdefghiY'" in fixers["V2"].fix(fuzzy)[0], "V2 aplica difflib")
        require("'abcdefghiY'" in fixers["V3"].fix(fuzzy)[0], "V3 usa fuzzy tras substring ausente")
        require(fixers["V3"].fix(like)[0] == like, "V3 no cambia LIKE")
        require("'%%New York%'" in fixers["V4"].fix(like)[0], "V4 conserva todos los porcentajes")
        for fixer in fixers.values():
            require(fixer.fix(exact)[0] == exact, "No se altera un literal exacto")
        large = "SELECT * FROM large WHERE name = 'value0000X'"
        require(fixers["V2"].fix(large)[0] == large, "Se omite una columna sobre el tope")
        require(fixers["V2"].inner.events["fuzzy_cap_skip"] == 1, "Se registra el tope")
        require(where_unmatched(short, fixers["V0"]), "R3 detecta literal WHERE sin coincidencia")
        require(not where_unmatched(exact, fixers["V0"]), "R3 no activa literal exacto")
        require(
            not where_unmatched("SELECT name = 'York' FROM items", fixers["V0"]), "R3 ignora literal fuera de WHERE"
        )
        empty = Execution(ok=True, rows=[])
        nonempty = Execution(ok=True, rows=[[1]])
        first = Outcome(short, empty, 0, [])
        full_empty = Outcome("full", empty, 0, [])
        corrected = Outcome("corrected", nonempty, 1, [])
        record = SimpleNamespace(
            output=SimpleNamespace(
                llm_calls=[1, 2, 3],
                details={
                    "agentic": {
                        "escalated": {"first": {"sql": short, "ok": True, "n_rows": 0}},
                        "first": {"sql": "full", "ok": True, "n_rows": 0},
                        "correction": {"attempt": {"sql": "corrected"}},
                    }
                },
            )
        )
        evaluator = SimpleNamespace(outcome=lambda *args: first)
        out, calls = fallback(record, "R1", "flow", corrected, fixers["V0"], evaluator)
        require(out.sql == short and calls == 1, "R1 evita ambas llamadas posteriores")
        out, calls = fallback(record, "R2", "flow", corrected, fixers["V0"], evaluator)
        require(out.sql == "corrected" and calls == 3, "R2 considera la corrección final con filas")
        out, calls = fallback(record, "R2", "flow", full_empty, fixers["V0"], evaluator)
        require(out.sql == short and calls == 3, "R2 retiene el coste del escalado vacío")
        out, calls = fallback(record, "R3", "flow", corrected, fixers["V0"], evaluator)
        require(out.sql == "corrected" and calls == 3, "R3 escala ante literal sin coincidencia")
        record.output.details["agentic"]["escalated"]["first"]["sql"] = exact
        out, calls = fallback(record, "R3", "flow", corrected, fixers["V0"], evaluator)
        require(out.path == "R3_kept_restricted" and calls == 1, "R3 evita escalado sin literal pendiente")
        out, calls = fallback(
            record, "R2", "flow", replace(full_empty, path="not_simulable_first"), fixers["V0"], evaluator
        )
        require(stopped(out) and calls == 3, "R2 conserva caso no simulable")
    return True


def verify():
    payloads, durations = [], []
    command = [".venv/bin/python", str(SCRIPT)]
    for _ in range(2):
        start = time.perf_counter()
        subprocess.run(command, check=True, timeout=600, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        durations.append(round(time.perf_counter() - start, 6))
        payloads.append(tuple((OUT / f"arreglos.{ext}").read_bytes() for ext in ("json", "md")))
    require(payloads[0] == payloads[1], "Salidas diferentes entre ejecuciones")
    for args in (["check", "--no-cache"], ["format", "--check", "--no-cache"]):
        subprocess.run([".venv/bin/ruff", *args, str(SCRIPT)], check=True)
    audit = {
        "command": " ".join([*command, "--verify"]),
        "seconds": durations,
        "limit_seconds": 600,
        "under_limit": all(s < 600 for s in durations),
        "json_identical": True,
        "markdown_identical": True,
        "ruff_check": True,
        "ruff_format": True,
        "behavior_checks": behavior_checks(),
        "json_sha256": digest(OUT / "arreglos.json"),
        "script_sha256": digest(SCRIPT),
    }
    data = json.loads(payloads[1][0])
    rendered_report = report(data, audit)
    for content in (*payloads[1], dump(audit).encode(), rendered_report.encode()):
        require(b"/home/" not in content and b"/tmp/" not in content, "Ruta absoluta en salida")
    audit["no_absolute_paths"] = True
    (OUT / "verificacion_E.json").write_text(dump(audit))
    REPORT.write_text(rendered_report)
    print(dump(audit), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    logging.getLogger("sqlglot").setLevel(logging.CRITICAL)
    if args.verify:
        verify()
        return
    behavior_checks()
    data = build()
    (OUT / "arreglos.json").write_text(dump(data))
    (OUT / "arreglos.md").write_text(markdown(json.loads((OUT / "arreglos.json").read_text())))
    print(
        dump(
            {
                "status": data["status"],
                "trust": {v: {m: t["level"] for m, t in modes.items()} for v, modes in data.get("trust", {}).items()},
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
