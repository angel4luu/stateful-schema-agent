# ruff: noqa: E501  # Prosa del informe generado en español.
"""Análisis C offline: comprobación EX y simulaciones del buscador de valores."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import os
import statistics
import subprocess
import sys
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, replace
from pathlib import Path
from time import perf_counter

sys.dont_write_bytecode = True

from mapa import OUT, RUNS, digest, dump, fmt, load_runs, pct, require, table  # noqa: E402

from schema_agent.agentic.steps import Attempt, CorrectionStep, choose_final  # noqa: E402
from schema_agent.agentic.types import CorrectionTrigger  # noqa: E402
from schema_agent.cli import _inherit_pair_data  # noqa: E402
from schema_agent.data.schema import get_schema  # noqa: E402
from schema_agent.fewshot.errors import value_error  # noqa: E402
from schema_agent.fewshot.values import ValueFixer  # noqa: E402
from schema_agent.gate.stats import PairedBootstrap, Ratio, _percentile  # noqa: E402
from schema_agent.harness.sql_exec import execute  # noqa: E402
from schema_agent.metrics.official import OfficialMetrics  # noqa: E402
from schema_agent.state.elements import SqlElementExtractor  # noqa: E402
from schema_agent.state.types import ParseStatus  # noqa: E402

SCRIPT = OUT / "valores.py"
REPORT = Path("specs/007-valores-ejemplos/codex_cierre_C_informe.md")
C_RUNS = {
    "ag": RUNS["ag"],
    "base": RUNS["base"],
    "g_ag": "20261204-141158_A-min_train_s2026",
    "g_e2": "20261206-173146_A-min-estado-col_train_s2026",
}
ROOTS = {
    run: Path("../datos_externos") / ("cosql_ampliado" if run.startswith("g_") else "sparc_ampliado") / "n100"
    for run in C_RUNS
}


def load_c() -> tuple:
    # Regla global del handoff: las ocho ejecuciones de ajuste mantienen las mismas claves.
    load_runs([])
    pairs = _inherit_pair_data(
        argparse.Namespace(
            runs_dir="runs",
            level=None,
            data_root=None,
            pair=[(C_RUNS["ag"], C_RUNS["base"]), (C_RUNS["g_ag"], C_RUNS["g_e2"])],
        )
    )
    loaded = dict(zip(C_RUNS, [pairs[0][0], pairs[0][1], pairs[1][0], pairs[1][1]], strict=True))
    rows, provenance = {}, {}
    for run, item in loaded.items():
        root = ROOTS[run]
        count = 3087 if run.startswith("g_") else 780
        require(
            item.run.state == "completed" and item.run.sample["split"] == "train",
            f"Ejecución no completa de train: {run}",
        )
        require(len(item.records) == count, f"Cantidad de turnos distinta del handoff: {run}")
        require(
            digest(root / "tables.json") == item.run.data["tables_sha256"], f"Huella de tables.json distinta: {run}"
        )
        ordered = sorted(item.records, key=lambda r: (r.dialogue_index, r.turn))
        require(len({(r.dialogue_index, r.turn) for r in ordered}) == count, f"Claves duplicadas: {run}")
        for r in ordered:
            require((root / "database" / r.db_id / (r.db_id + ".sqlite")).is_file(), f"Falta una base: {run}")
            require(
                {"first", "correction", "final_sql", "reason"} <= r.output.details["agentic"].keys(),
                f"Traza incompleta: {run}",
            )
            require(r.output.sql == r.output.details["agentic"]["final_sql"], f"SQL final distinto de la traza: {run}")
        rows[run] = ordered
        path = Path("runs") / C_RUNS[run]
        provenance[run] = {
            "root": str(root),
            "tables_sha256": digest(root / "tables.json"),
            "run_json_sha256": digest(path / "run.json"),
            "turns_jsonl_sha256": digest(path / "turns.jsonl"),
            "turns": count,
            "dialogues": len({r.dialogue_index for r in ordered}),
        }
    for a, b in (("ag", "base"), ("g_ag", "g_e2")):
        require(
            [(r.dialogue_index, r.turn, r.db_id, r.gold_sql) for r in rows[a]]
            == [(r.dialogue_index, r.turn, r.db_id, r.gold_sql) for r in rows[b]],
            f"Par desalineado: {a}/{b}",
        )
    return rows, provenance


def make_metrics() -> dict:
    import nltk

    # Se exige el recurso local antes de entrar en OfficialMetrics; no se permite la descarga automática.
    nltk.data.find("tokenizers/punkt_tab/english/")
    nltk.word_tokenize("local check")
    return {name: OfficialMetrics(root) for name, root in ROOTS.items()}


def silent_score(metrics: OfficialMetrics, record, sql: str):
    # El evaluador oficial puede emitir diagnósticos: jamás se publican SQL o valores CoSQL.
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return metrics.score_turn(record.db_id, sql, record.gold_sql)


def sanity(rows: dict, scorers: dict) -> tuple:
    result, executions, scores = {}, {}, {}
    for run, records in rows.items():
        matches, gold_errors, parse_failed = 0, 0, 0
        executions[run], scores[run] = [], []
        flow_mismatches = Counter()
        for r in records:
            execution = execute(ROOTS[run] / "database" / r.db_id / (r.db_id + ".sqlite"), r.output.sql)
            score = silent_score(scorers[run], r, r.output.sql)
            executions[run].append(execution)
            scores[run].append(score.ex)
            matches += score.ex == r.ex
            gold_errors += score.gold_error is not None
            parse_failed += score.qm_parse_failed
            flow_mismatches["ok"] += execution.ok != r.execution.ok
            flow_mismatches["empty"] += (execution.ok and not execution.rows) != (
                r.execution.ok and not r.execution.rows
            )
        result[run] = {
            "turns": len(records),
            "same_ex": matches,
            "different_ex": len(records) - matches,
            "agreement_pct": pct(matches, len(records)),
            "at_least_99_pct": 100 * matches >= 99 * len(records),
            "gold_errors": gold_errors,
            "qm_parse_failed": parse_failed,
            "execution_state_mismatches": dict(flow_mismatches),
        }
        print(f"Sanidad {run}: {matches}/{len(records)} EX coincidentes", flush=True)
    return result, executions, scores


SCOPES = {"t_ge_2": "t ≥ 2", "t1": "turno 1", "all": "todos", "t2": "turno 2", "t3": "turno 3", "t_ge_4": "t ≥ 4"}
MAIN_SCOPES = ("t_ge_2", "t1", "all")
STATUSES = ("exact", "replaced", "ambiguous", "no_match", "no_table", "unparseable")
PATHS = (
    "unchanged",
    "first_fixed",
    "correction_fixed",
    "correction_rejected",
    "avoided_escalation",
    "avoided_correction",
    "not_simulable_escalated",
    "not_simulable_first",
    "not_simulable_correction",
    "trace_mismatch_fallback",
)
TIMING_FILE = OUT / "tiempos_C.json"


def scope_indices(records: list) -> dict:
    return {
        "all": list(range(len(records))),
        "t1": [i for i, r in enumerate(records) if r.turn == 1],
        "t_ge_2": [i for i, r in enumerate(records) if r.turn >= 2],
        "t2": [i for i, r in enumerate(records) if r.turn == 2],
        "t3": [i for i, r in enumerate(records) if r.turn == 3],
        "t_ge_4": [i for i, r in enumerate(records) if r.turn >= 4],
    }


@dataclass
class Outcome:
    sql: str
    execution: object
    ex: int
    fixes: list
    path: str = "unchanged"
    avoided_escalations: int = 0
    avoided_corrections: int = 0


def fixed_type(fixes: list) -> str | None:
    replacements = [f for f in fixes if f.status == "replaced"]
    if not replacements:
        return None
    return "case_only" if all(f.literal.lower() == f.value.lower() for f in replacements) else "other"


def score_changed(scorer, record, sql: str, fallback: dict) -> int:
    if sql not in fallback:
        fallback[sql] = silent_score(scorer, record, sql).ex
    return fallback[sql]


def simulate_flow(
    record, run: str, fixer: ValueFixer, final: Outcome, original_execution, original_ex: int, scorer
) -> Outcome:
    """Recorrido sin llamadas al modelo; toda incertidumbre conserva el SQL final reparado."""
    trace = record.output.details["agentic"]
    cached_fixes = {record.output.sql: (final.sql, final.fixes)}
    executions = {record.output.sql: original_execution, final.sql: final.execution}
    scores = {record.output.sql: original_ex, final.sql: final.ex}
    steps = []
    if "escalated" in trace:
        steps.append(("escalated", trace["escalated"]["first"]))
    steps.append(("first", trace["first"]))
    if trace["correction"] is not None:
        steps.append(("correction", trace["correction"]["attempt"]))
    first_attempt = None
    applied = []
    for stage, stored in steps:
        require({"sql", "ok", "n_rows", "parse_ok"} <= stored.keys(), f"Traza sin campos necesarios: {run}")
        old = stored["sql"]
        if old not in cached_fixes:
            cached_fixes[old] = fixer.fix(old)
        sql, fixes = cached_fixes[old]
        applied.extend(fixes)
        changed = sql != old
        if sql not in executions:
            executions[sql] = execute(fixer.db_file, sql)
        execution = executions[sql]
        has_rows = execution.ok and bool(execution.rows)
        if changed and not has_rows:
            return replace(final, path=f"not_simulable_{stage}")
        if not changed and (execution.ok != stored["ok"] or len(execution.rows) != stored["n_rows"]):
            return replace(final, path="trace_mismatch_fallback")
        if stage == "escalated":
            if has_rows:
                return Outcome(
                    sql,
                    execution,
                    score_changed(scorer, record, sql, scores),
                    applied,
                    "avoided_escalation",
                    1,
                    int(trace["correction"] is not None),
                )
            continue
        if stage == "first":
            if has_rows:
                avoided = int(trace["correction"] is not None)
                path = "avoided_correction" if avoided else ("first_fixed" if changed else "unchanged")
                return Outcome(sql, execution, score_changed(scorer, record, sql, scores), applied, path, 0, avoided)
            first_attempt = Attempt(sql, execution, stored["parse_ok"])
            continue
        require(first_attempt is not None, f"Corrección sin primer intento: {run}")
        parsed = (
            SqlElementExtractor(fixer.schema).extract(sql).parse_status is ParseStatus.OK
            if changed
            else stored["parse_ok"]
        )
        correction = CorrectionStep(
            CorrectionTrigger(trace["correction"]["trigger"]), "", Attempt(sql, execution, parsed)
        )
        chosen, _reason = choose_final(first_attempt, correction)
        path = ("correction_fixed" if chosen == sql else "correction_rejected") if changed else "unchanged"
        return Outcome(chosen, executions[chosen], score_changed(scorer, record, chosen, scores), applied, path)
    return replace(final, path="unchanged")


def change_counts(records: list, outcomes: list[Outcome], before: list[int], indices: list[int]) -> dict:
    wins = sum(before[i] == 0 and outcomes[i].ex == 1 for i in indices)
    losses = sum(before[i] == 1 and outcomes[i].ex == 0 for i in indices)
    return {
        "turns": len(indices),
        "wins": wins,
        "losses": losses,
        "unchanged": len(indices) - wins - losses,
        "net": wins - losses,
    }


def summarize(
    records: list, outcomes: list[Outcome], executions: list, before: list[int], bootstrap: PairedBootstrap
) -> dict:
    scopes = scope_indices(records)
    # Se conserva gold para la heurística importada, nunca se usa para decidir qué valor sustituir.
    prior_records = [replace(r, ex=before[i], execution=executions[i]) for i, r in enumerate(records)]
    after_records = [
        replace(r, ex=outcomes[i].ex, execution=outcomes[i].execution, output=replace(r.output, sql=outcomes[i].sql))
        for i, r in enumerate(records)
    ]
    before_value = [value_error(r) for r in prior_records]
    after_value = [value_error(r) for r in after_records]
    result = {}
    for scope, indices in scopes.items():
        n = len(indices)
        counts = change_counts(records, outcomes, before, indices)
        b = sum(before[i] for i in indices)
        a = sum(outcomes[i].ex for i in indices)
        require(a - b == counts["net"], "Saldo EX inconsistente")
        row = {
            **counts,
            "before_correct": b,
            "after_correct": a,
            "before_ex_pct": pct(b, n),
            "after_ex_pct": pct(a, n),
            "delta_pp": pct(a - b, n),
            "value_error_before": sum(before_value[i] for i in indices),
            "value_error_after": sum(after_value[i] for i in indices),
            "value_error_before_pct": pct(sum(before_value[i] for i in indices), n),
            "value_error_after_pct": pct(sum(after_value[i] for i in indices), n),
            "empty_before": sum(executions[i].ok and not executions[i].rows for i in indices),
            "empty_after": sum(outcomes[i].execution.ok and not outcomes[i].execution.rows for i in indices),
            "execution_error_before": sum(not executions[i].ok for i in indices),
            "execution_error_after": sum(not outcomes[i].execution.ok for i in indices),
            "sql_changed": sum(outcomes[i].sql != records[i].output.sql for i in indices),
        }
        if scope in MAIN_SCOPES:
            groups = {}
            for i in indices:
                groups.setdefault(records[i].dialogue_index, []).append(i)
            interval = bootstrap.interval(
                [
                    (
                        Ratio(sum(before[i] for i in groups[d]), len(groups[d])),
                        Ratio(sum(outcomes[i].ex for i in groups[d]), len(groups[d])),
                    )
                    for d in sorted(groups)
                ]
            )
            row["delta_ci"] = interval.to_dict()
            row["ci_lower_nonnegative"] = interval.low_pp >= 0
        result[scope] = row
    return result


def apply_run(run: str, records: list, executions: list, before: list[int], scorer) -> tuple:
    fixers = {}
    final, flow, times = [], [], []
    statuses = Counter({s: 0 for s in STATUSES})
    replacement_types = Counter({"case_only": 0, "other": 0})
    for i, r in enumerate(records):
        if r.db_id not in fixers:
            root = ROOTS[run]
            fixers[r.db_id] = ValueFixer(root / "database" / r.db_id / (r.db_id + ".sqlite"), get_schema(r.db_id, root))
        fixer = fixers[r.db_id]
        start = perf_counter()
        fixed_sql, fixes = fixer.fix(r.output.sql)
        times.append((perf_counter() - start) * 1000)
        statuses.update(f.status for f in fixes)
        for f in fixes:
            if f.status == "replaced":
                replacement_types["case_only" if f.literal.lower() == f.value.lower() else "other"] += 1
        if fixed_sql != r.output.sql:
            execution = execute(fixer.db_file, fixed_sql)
            ex = silent_score(scorer, r, fixed_sql).ex
        else:
            execution, ex = executions[i], before[i]
        final.append(Outcome(fixed_sql, execution, ex, fixes))
        flow.append(simulate_flow(r, run, fixer, final[-1], executions[i], before[i], scorer))
    bootstrap = PairedBootstrap(resamples=10_000, seed=2026)
    final_summary = summarize(records, final, executions, before, bootstrap)
    flow_summary = summarize(records, flow, executions, before, bootstrap)
    replaced_indices = [i for i, o in enumerate(final) if any(f.status == "replaced" for f in o.fixes)]
    type_by_scope = {}
    for scope, indices in scope_indices(records).items():
        type_by_scope[scope] = {}
        for kind in ("all_replaced", "case_only", "other"):
            selected = [
                i
                for i in indices
                if i in replaced_indices and (kind == "all_replaced" or fixed_type(final[i].fixes) == kind)
            ]
            type_by_scope[scope][kind] = change_counts(records, final, before, selected)
    path_counts = {}
    for scope, indices in scope_indices(records).items():
        path_counts[scope] = {
            "paths": {path: sum(flow[i].path == path for i in indices) for path in PATHS},
            "avoided_escalations": sum(flow[i].avoided_escalations for i in indices),
            "avoided_corrections": sum(flow[i].avoided_corrections for i in indices),
            "not_simulable": sum(
                flow[i].path.startswith("not_simulable_") or flow[i].path == "trace_mismatch_fallback" for i in indices
            ),
        }
        require(sum(path_counts[scope]["paths"].values()) == len(indices), "Los caminos no particionan los turnos")
    report = {
        "status_counts": dict(statuses),
        "literal_replacements_by_type": dict(replacement_types),
        "turns_with_replacement": len(replaced_indices),
        "turns_with_replacement_pct": pct(len(replaced_indices), len(records)),
        "replacement_outcomes": type_by_scope,
        "final_sql_simulation": final_summary,
        "flow_simulation": flow_summary,
        "flow_paths": path_counts,
        "C1_run": final_summary["t_ge_2"]["net"] >= 0
        and final_summary["all"]["losses"] <= final_summary["all"]["wins"],
    }
    if run in ("ag", "base"):
        report["examples"] = {}
        for label, direction in (("wins", 1), ("losses", -1)):
            examples = []
            for i in replaced_indices:
                if final[i].ex - before[i] == direction:
                    r = records[i]
                    examples.append(
                        {
                            "dialogue_index": r.dialogue_index,
                            "turn": r.turn,
                            "question": r.input["question"],
                            "replacements": [
                                {"before": f.literal, "after": f.value}
                                for f in final[i].fixes
                                if f.status == "replaced"
                            ],
                        }
                    )
            report["examples"][label] = examples[:10]
    timing = {
        scope: {
            "turns": len(indices),
            "median_ms": round(statistics.median(times[i] for i in indices), 6),
            "p95_ms": round(_percentile(sorted(times[i] for i in indices), 0.95), 6),
        }
        for scope, indices in scope_indices(records).items()
        if scope in MAIN_SCOPES
    }
    return report, timing


def build() -> tuple:
    rows, provenance = load_c()
    scorers = make_metrics()
    checks, executions, scores = sanity(rows, scorers)
    passed = all(r["at_least_99_pct"] for r in checks.values())
    base = {"analysis": "C", "runs": C_RUNS, "provenance": provenance, "sanity": checks, "sanity_passed": passed}
    (OUT / "sanidad_C.json").write_text(dump({**base, "stage": "sanity"}))
    if not passed:
        return {**base, "status": "stopped_sanity", "criteria": {"C1": None, "C2": None}}, {}
    reports, measured = {}, {}
    for run in C_RUNS:
        reports[run], measured[run] = apply_run(run, rows[run], executions[run], scores[run], scorers[run])
        print(f"Simulaciones {run} completadas", flush=True)
    sources = {
        str(p): digest(p)
        for p in (
            SCRIPT,
            OUT / "mapa.py",
            Path("src/schema_agent/fewshot/values.py"),
            Path("src/schema_agent/metrics/official.py"),
            Path("src/schema_agent/agentic/steps.py"),
        )
    }
    fingerprint = hashlib.sha256(dump({"provenance": provenance, "sources": sources}).encode()).hexdigest()
    benchmark = json.loads(TIMING_FILE.read_text()) if TIMING_FILE.exists() else {}
    if benchmark.get("fingerprint") != fingerprint:
        benchmark = {
            "fingerprint": fingerprint,
            "method": "Primera medición real de ValueFixer.fix por turno del SQL final, con esquema ya preparado; excluye ejecución SQL y evaluación EX. Se conserva como referencia para este código y estas entradas. No se cachean resultados SQL ni puntuaciones entre ejecuciones.",
            "runs": measured,
        }
        TIMING_FILE.write_text(dump(benchmark))
    definitions = {
        "scoring": "Se usa OfficialMetrics(root).score_turn(...).ex, como el arnés, incluida su sustitución textual de value por 1. La ejecución para vacíos/errores usa el SQL original mediante execute en modo solo lectura. No se usa score_ex como sustituto.",
        "baseline": "Se compara contra el EX reejecutado de cada SQL original, evitando atribuir diferencias de reevaluación al buscador. La comprobación de sanidad publica por separado su acuerdo con el EX almacenado.",
        "statuses": "Se cuentan los registros devueltos por ValueFixer: exact, replaced, ambiguous, no_match y no_table por literal candidato. unparseable es un registro centinela por SQL o fallo de búsqueda y no representa un literal. Las fechas omitidas por el fixer no generan registro.",
        "replacement_type": "Un literal es case_only si antes.lower()==después.lower(); diferencias de espacios son other. Un turno es case_only solo si todas sus sustituciones son de ese tipo; los mixtos pertenecen a other. Ganancias/pérdidas son cambios de EX, no meros cambios de categoría.",
        "value_error": "Se importa value_error sin modificarlo y se aplica a registros reconstruidos con SQL, ejecución y EX antes/después. Por definición de la función, el turno inicial no pertenece a esa categoría.",
        "flow": "Se visita escalated.first cuando existe, después first y después correction.attempt cuando existe. Se aplica ValueFixer antes de ejecutar cada paso. Se reutilizan dentro de un turno resultados idénticos ya calculados; no hay caché persistente de SQL o EX.",
        "flow_stop": "Una salida reparada con filas detiene el flujo en ese paso. En escalated.first evita el escalado y también la corrección posterior si estaba registrada; en first evita la corrección pendiente. Esos contadores pueden solaparse. Un paso modificado que sigue fallando o vacío se marca no simulable y usa el SQL final reparado, incluso en la corrección terminal, siguiendo la regla conservadora del handoff.",
        "flow_selection": "En la corrección se reutiliza choose_final, con el análisis de SqlElementExtractor para SQL modificado. Una discrepancia entre la ejecución actual de un paso sin modificar y su estado almacenado usa también el resultado final reparado y se cuenta aparte.",
        "implementation_difference": "La segunda simulación sigue la intervención antes de cada paso solicitada en el handoff. En el código actual de fewshot/configs.py, la búsqueda de valores de la corrección se aplica después de que se eligió la corrección (reason=corrected). Por ello no se presenta esta simulación como una reproducción literal de ese detalle de la configuración actual.",
        "criteria": "C1 y C2 se evalúan solo sobre la simulación del SQL final: C1 exige ΔEX t≥2 ≥0 y pérdidas≤ganancias sobre todos los turnos de cada ejecución; C2 exige límite inferior del IC de ΔEX t≥2 en g_e2 ≥0. El flujo se informa separadamente.",
        "bootstrap": {
            "resamples": 10_000,
            "seed": 2026,
            "level": 0.95,
            "unit": "diálogo",
            "estimand": "diferencia de proporciones agregadas de turnos",
        },
        "timing": "Los tiempos físicos no son deterministas. valores.json incorpora la primera medición real conservada en tiempos_C.json para la huella de código/entradas. Las ejecuciones posteriores recalculan todo el SQL y EX y reutilizan únicamente esa medición de referencia para permitir comparación byte a byte. La verificación conserva además los tiempos medidos en cada repetición.",
    }
    limitations = [
        "En ambas simulaciones, los turnos posteriores mantienen el historial predicho de la ejecución original; no se generan respuestas nuevas ni se mide el efecto de un historial modificado.",
        "La simulación principal modifica el SQL final. El comportamiento antes de escalados y correcciones se describe solo mediante la segunda simulación y su fallback para turnos no simulables.",
        definitions["implementation_difference"],
        definitions["flow_stop"],
        definitions["timing"],
        "Los agregados de CoSQL no incluyen preguntas, SQL, valores de base ni filas por turno. Los ejemplos se restringen a SParC train y al máximo indicado por tabla.",
    ]
    return {
        **base,
        "status": "completed",
        "source_hashes": sources,
        "definitions": definitions,
        "results": reports,
        "timing_reference": {"path": str(TIMING_FILE), **benchmark},
        "criteria": {
            "C1": all(r["C1_run"] for r in reports.values()),
            "C2": reports["g_e2"]["final_sql_simulation"]["t_ge_2"]["ci_lower_nonnegative"],
        },
        "checks": {
            "all_eight_tuning_keys_aligned": True,
            "data_root_hashes_match": True,
            "no_dev_access": True,
            "cosql_aggregates_only": True,
            "flow_paths_partition_turns": True,
        },
        "contradictions": [],
        "limitations": limitations,
    }, measured


def sanity_markdown(data: dict) -> list[str]:
    return [
        "## Sanidad previa",
        "",
        *table(
            ["Run", "Turnos", "EX idéntico", "EX diferente", "Acuerdo %", "≥99 %", "Errores de gold"],
            [
                [
                    run,
                    r["turns"],
                    r["same_ex"],
                    r["different_ex"],
                    r["agreement_pct"],
                    r["at_least_99_pct"],
                    r["gold_errors"],
                ]
                for run, r in data["sanity"].items()
            ],
        ),
    ]


def summary_table(data: dict, simulation: str, scope: str) -> list[str]:
    return table(
        [
            "Run",
            "n",
            "EX antes %",
            "EX después %",
            "Ganancias",
            "Pérdidas",
            "ΔEX pp",
            "IC inferior",
            "IC superior",
            "Error de valor antes / después",
            "Vacíos antes / después",
            "Errores ejecución antes / después",
        ],
        [
            [
                run,
                r["turns"],
                r["before_ex_pct"],
                r["after_ex_pct"],
                r["wins"],
                r["losses"],
                r["delta_pp"],
                r["delta_ci"]["low_pp"],
                r["delta_ci"]["high_pp"],
                f"{r['value_error_before']} / {r['value_error_after']}",
                f"{r['empty_before']} / {r['empty_after']}",
                f"{r['execution_error_before']} / {r['execution_error_after']}",
            ]
            for run, item in data["results"].items()
            for r in [item[simulation][scope]]
        ],
    )


def criteria_markdown(data: dict) -> list[str]:
    lines = ["## Criterios preestablecidos", "", data["definitions"]["criteria"], ""]
    lines += table(
        ["Run", "ΔEX final t ≥ 2 pp", "Ganancias (todos)", "Pérdidas (todos)", "C1 por run"],
        [
            [
                run,
                row["final_sql_simulation"]["t_ge_2"]["delta_pp"],
                row["final_sql_simulation"]["all"]["wins"],
                row["final_sql_simulation"]["all"]["losses"],
                row["C1_run"],
            ]
            for run, row in data["results"].items()
        ],
    )
    low = data["results"]["g_e2"]["final_sql_simulation"]["t_ge_2"]["delta_ci"]["low_pp"]
    lines += [
        f"C1 conjunto: **{fmt(data['criteria']['C1'])}**. C2: **{fmt(data['criteria']['C2'])}**; límite inferior en g_e2: {fmt(low)} pp.",
        "",
    ]
    return lines


def markdown(data: dict) -> str:
    lines = [
        "# Análisis C: búsqueda de valores sobre SQL existente",
        "",
        "Se informa una evaluación offline sin llamadas al modelo. Las conexiones de ejecución y búsqueda son de solo lectura.",
        "",
    ]
    lines += table(
        ["Run", "Identificador", "Raíz validada", "SHA-256 tables.json"],
        [
            [run, rid, data["provenance"][run]["root"], data["provenance"][run]["tables_sha256"]]
            for run, rid in data["runs"].items()
        ],
    )
    lines += sanity_markdown(data)
    if not data["sanity_passed"]:
        return "\n".join(
            [
                *lines,
                "Se detiene el análisis: alguna ejecución no alcanza el acuerdo mínimo. No se aplicó ValueFixer ni se evaluaron C1/C2.",
                "",
            ]
        )
    lines += criteria_markdown(data)
    lines += ["## Definiciones", ""]
    for name, definition in data["definitions"].items():
        if name == "bootstrap":
            lines += [
                f"- Bootstrap: {definition['resamples']} remuestras, semilla {definition['seed']}, nivel {definition['level']}, unidad {definition['unit']}; {definition['estimand']}."
            ]
        else:
            lines += [f"- **{name}**: {definition}"]
    lines += ["", "## Simulación sobre SQL final", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", "", *summary_table(data, "final_sql_simulation", scope)]
    lines += ["## Estados del buscador y sustituciones", "", data["definitions"]["statuses"], ""]
    lines += table(
        ["Run", *STATUSES, "Turnos con sustitución", "% de turnos", "Literales: solo caso", "Literales: otros"],
        [
            [
                run,
                *[row["status_counts"][s] for s in STATUSES],
                row["turns_with_replacement"],
                row["turns_with_replacement_pct"],
                row["literal_replacements_by_type"]["case_only"],
                row["literal_replacements_by_type"]["other"],
            ]
            for run, row in data["results"].items()
        ],
    )
    for run, row in data["results"].items():
        lines += [f"### Sustituciones: {run}", ""]
        lines += table(
            ["Estrato", "Tipo de turno", "Turnos", "Ganancias", "Pérdidas", "Sin cambio EX"],
            [
                [SCOPES[scope], kind, r["turns"], r["wins"], r["losses"], r["unchanged"]]
                for scope in SCOPES
                for kind, r in row["replacement_outcomes"][scope].items()
            ],
        )
    lines += ["## Simulación dentro del flujo", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", "", *summary_table(data, "flow_simulation", scope)]
        lines += table(
            ["Run", "Escalados evitados", "Correcciones evitadas", "No simulables / fallback"],
            [
                [
                    run,
                    r["flow_paths"][scope]["avoided_escalations"],
                    r["flow_paths"][scope]["avoided_corrections"],
                    r["flow_paths"][scope]["not_simulable"],
                ]
                for run, r in data["results"].items()
            ],
        )
        lines += table(
            ["Camino", *C_RUNS],
            [[path, *[data["results"][run]["flow_paths"][scope]["paths"][path] for run in C_RUNS]] for path in PATHS],
        )
    lines += ["## Tasas de errores de valor", ""]
    lines += table(
        ["Simulación", "Run", "Estrato", "% antes", "% después"],
        [
            [
                simulation,
                run,
                SCOPES[scope],
                r[simulation][scope]["value_error_before_pct"],
                r[simulation][scope]["value_error_after_pct"],
            ]
            for simulation in ("final_sql_simulation", "flow_simulation")
            for run, r in data["results"].items()
            for scope in MAIN_SCOPES
        ],
    )
    lines += [
        "## Tiempo del buscador por turno",
        "",
        data["timing_reference"]["method"],
        "",
        data["definitions"]["timing"],
        "",
    ]
    lines += table(
        ["Run", "Estrato", "Turnos", "Mediana ms", "p95 ms"],
        [
            [run, SCOPES[scope], values[scope]["turns"], values[scope]["median_ms"], values[scope]["p95_ms"]]
            for run, values in data["timing_reference"]["runs"].items()
            for scope in MAIN_SCOPES
        ],
    )
    lines += ["## Ejemplos de SParC train", ""]
    for run in ("ag", "base"):
        for event in ("wins", "losses"):
            examples = data["results"][run]["examples"][event]
            lines += [f"### {run}: {'ganancias' if event == 'wins' else 'pérdidas'}", ""]
            lines += table(
                ["Diálogo", "Turno", "Pregunta", "Literal antes → después"],
                [
                    [
                        e["dialogue_index"],
                        e["turn"],
                        e["question"].replace("|", "\\|").replace("\n", " "),
                        "; ".join(f"{f['before']} → {f['after']}" for f in e["replacements"])
                        .replace("|", "\\|")
                        .replace("\n", " "),
                    ]
                    for e in examples
                ],
            )
            if not examples:
                lines += ["No se registran casos de este tipo.", ""]
    lines += [
        "## Comprobaciones y límites",
        "",
        *[f"- {k}: {fmt(v)}." for k, v in data["checks"].items()],
        f"- Contradicciones con los datos: {len(data['contradictions'])}.",
        *[f"- {limit}" for limit in data["limitations"]],
        "",
    ]
    return "\n".join(lines)


def report_markdown(data: dict, audit: dict) -> str:
    lines = [
        "# Informe de Codex — cierre MVP, análisis C",
        "",
        "## Ejecución",
        "",
        "Desde `artefacto/`:",
        "",
        "```sh",
        audit["command"],
        "```",
        "",
        f"Duraciones de las ejecuciones verificadas: {fmt(audit['seconds'][0])} s y {fmt(audit['seconds'][1])} s; límite por ejecución: {audit['limit_seconds']} s.",
        "",
        "Artefactos: [script](../../resultados/exploracion/cierre_mvp/codex/valores.py), [JSON](../../resultados/exploracion/cierre_mvp/codex/valores.json), [tablas](../../resultados/exploracion/cierre_mvp/codex/valores.md), [tiempos de referencia](../../resultados/exploracion/cierre_mvp/codex/tiempos_C.json) y [verificación](../../resultados/exploracion/cierre_mvp/codex/verificacion_C.json).",
        "",
    ]
    lines += sanity_markdown(data)
    if not data["sanity_passed"]:
        return "\n".join(
            [
                *lines,
                "Se detuvo el análisis por acuerdo insuficiente. C1/C2 no se evaluaron.",
                "",
                "## Lectura de Codex",
                "",
                "Opinión: se considera necesario resolver la diferencia de reevaluación antes de medir sustituciones de valores.",
                "",
            ]
        )
    lines += criteria_markdown(data)
    for simulation, label in (("final_sql_simulation", "SQL final"), ("flow_simulation", "Flujo")):
        lines += [f"## {label}: resultados", ""]
        for scope in MAIN_SCOPES:
            lines += [f"### {SCOPES[scope]}", "", *summary_table(data, simulation, scope)]
    lines += [
        "## Controles y alcance",
        "",
        f"- Ruff check: {fmt(audit['ruff_check'])}; Ruff format: {fmt(audit['ruff_format'])}.",
        f"- JSON idéntico byte a byte: {fmt(audit['json_identical'])}; Markdown idéntico: {fmt(audit['markdown_identical'])}; ejecuciones bajo el límite: {fmt(audit['under_limit'])}.",
        f"- SHA-256 de valores.json: `{audit['json_sha256']}`.",
        f"- Comprobaciones de caminos y elección de SQL: {fmt(audit['behavior_checks'])}.",
        "- Las dos ejecuciones recalculan SQL, EX y sustituciones desde las bases. Únicamente se conserva la medición física de referencia de ValueFixer para que no rompa la igualdad de JSON; la verificación incluye las mediciones nuevas de ambas ejecuciones.",
        f"- Contradicciones con los datos: {len(data['contradictions'])}. Se verificaron cantidades, claves y huellas de tables.json; se usaron las raíces actuales indicadas por el handoff.",
        "- Se reutilizaron ValueFixer, value_error, el cargador, PairedBootstrap y choose_final mediante imports. La sanidad y los cambios de EX usan score_turn, incluyendo la sustitución del arnés.",
        "- Diferencia respecto al detalle de implementación actual: "
        + data["definitions"]["implementation_difference"],
        "",
        "## Qué no se hizo",
        "",
        "No se hicieron llamadas a modelos ni API, consultas de red ni gastos. No se leyó .env, ningún dev.json ni el análisis independiente de Claude. No se publicaron preguntas, SQL, valores ni filas por turno de CoSQL. No se generaron historiales nuevos ni se modificaron fuentes, pruebas, configuraciones, registros o bases. No se alteraron A o B ni el handoff; no se hizo commit, tag ni push. No se decidió la configuración S5.",
        "",
        "## Límites",
        "",
        *[f"- {limit}" for limit in data["limitations"]],
        "",
        "## Lectura de Codex",
        "",
        "Opinión: la decisión sobre el buscador debe apoyarse en el criterio del SQL final y distinguirlo de la simulación de flujo, que contiene resultados de sustitución para caminos no simulables.",
        "Un resultado favorable offline justificaría una comprobación posterior con historiales y llamadas reales antes de atribuirle el mismo efecto durante la ejecución.",
        "La diferencia detectada en el punto de aplicación de las correcciones debe resolverse al definir cualquier prueba posterior; la decisión sobre S5 corresponde a la autora.",
        "",
    ]
    return "\n".join(lines)


def behavior_checks() -> bool:
    from types import SimpleNamespace

    from schema_agent.models import Execution

    def attempt(sql, rows):
        return {"sql": sql, "ok": True, "n_rows": rows, "parse_ok": True}

    class FakeFixer:
        db_file = Path("unused.sqlite")
        schema = None

        def fix(self, sql):
            return sql, []

    # Se emplean resultados ya calculados: no se accede a la base ficticia.
    empty, success = Execution(ok=True, rows=[]), Execution(ok=True, rows=[[1]])
    fixed = Outcome("fixed", success, 1, [])
    record = SimpleNamespace(
        output=SimpleNamespace(
            sql="original",
            details={
                "agentic": {
                    "first": attempt("original", 0),
                    "correction": {"attempt": attempt("later", 1)},
                    "escalated": {"first": attempt("original", 0)},
                }
            },
        )
    )
    out = simulate_flow(record, "test", FakeFixer(), fixed, empty, 0, None)
    require(
        out.path == "avoided_escalation" and out.avoided_escalations == out.avoided_corrections == 1,
        "No se interrumpió el escalado reparado",
    )
    del record.output.details["agentic"]["escalated"]
    out = simulate_flow(record, "test", FakeFixer(), fixed, empty, 0, None)
    require(out.path == "avoided_correction" and out.avoided_corrections == 1, "No se evitó la corrección reparada")
    failed_fixed = Outcome("fixed", empty, 0, [])
    out = simulate_flow(record, "test", FakeFixer(), failed_fixed, empty, 0, None)
    require(
        out.path == "not_simulable_first" and out.sql == "fixed",
        "No se conservó el fallback cuando la reparación sigue vacía",
    )
    return True


def verify() -> None:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    command = [".venv/bin/python", str(SCRIPT)]
    durations, payloads, timings = [], [], []
    for _ in range(2):
        start = perf_counter()
        subprocess.run(command, check=True, env=env, timeout=600)
        durations.append(round(perf_counter() - start, 6))
        payloads.append(((OUT / "valores.json").read_bytes(), (OUT / "valores.md").read_bytes()))
        timings.append(json.loads((OUT / "tiempos_C_ultima_ejecucion.json").read_text()))
    check = subprocess.run(
        [".venv/bin/ruff", "check", "--no-cache", str(SCRIPT)], check=False, capture_output=True, text=True
    )
    formatting = subprocess.run(
        [".venv/bin/ruff", "format", "--check", "--no-cache", str(SCRIPT)], check=False, capture_output=True, text=True
    )
    require(check.returncode == 0, "Falla ruff check: " + check.stdout)
    require(formatting.returncode == 0, "Falla ruff format: " + formatting.stdout)
    require(payloads[0] == payloads[1], "Las dos ejecuciones no son idénticas")
    data = json.loads(payloads[1][0])
    audit = {
        "command": " ".join([*command, "--verify"]),
        "seconds": durations,
        "limit_seconds": 600,
        "under_limit": all(s < 600 for s in durations),
        "json_identical": payloads[0][0] == payloads[1][0],
        "markdown_identical": payloads[0][1] == payloads[1][1],
        "json_sha256": hashlib.sha256(payloads[1][0]).hexdigest(),
        "script_sha256": digest(SCRIPT),
        "ruff_check": check.returncode == 0,
        "ruff_format": formatting.returncode == 0,
        "behavior_checks": behavior_checks(),
        "new_timing_measurements": timings,
        "reference_timing_reused_only": True,
    }
    report = report_markdown(data, audit)
    for content in (*payloads[1], dump(audit).encode(), report.encode()):
        require(b"/home/" not in content and b"/tmp/" not in content, "Ruta absoluta en salida")
    (OUT / "verificacion_C.json").write_text(dump(audit))
    REPORT.write_text(report)
    print(dump({k: v for k, v in audit.items() if k != "new_timing_measurements"}), end="")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--repeat", action="append", default=[], help="El handoff vigente excluye repeticiones de modelos"
    )
    args = parser.parse_args()
    require(not args.repeat, "El handoff vigente no contempla repeticiones adicionales")
    logging.getLogger("sqlglot").setLevel(logging.CRITICAL)
    if args.verify:
        verify()
        return
    behavior_checks()
    data, timings = build()
    (OUT / "valores.json").write_text(dump(data))
    (OUT / "valores.md").write_text(markdown(json.loads((OUT / "valores.json").read_text())))
    (OUT / "tiempos_C_ultima_ejecucion.json").write_text(dump(timings))
    print(dump({"status": data["status"], "criteria": data["criteria"]}), flush=True)


if __name__ == "__main__":
    main()
