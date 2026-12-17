# ruff: noqa: E501, E402  # Prosa generada e imports tras desactivar bytecode.
"""Análisis D independiente, offline; ejecutar desde artefacto/."""

from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

sys.dont_write_bytecode = True

import sqlglot
from arreglos import compare
from mapa import OUT, digest, dump, fmt, pct, require, table
from sqlglot import exp
from valores import C_RUNS, MAIN_SCOPES, ROOTS, SCOPES, load_c, make_metrics, sanity, scope_indices, silent_score

from schema_agent.data.schema import get_schema
from schema_agent.fewshot.errors import clasificar, selection_error
from schema_agent.state.elements import SqlElementExtractor
from schema_agent.state.types import ParseStatus

SCRIPT = OUT / "d.py"
REPORT = Path("specs/007-valores-ejemplos/codex_cierre_D_informe.md")
DEFINITIONS = {
    "fallback": "Evento: agentic.escalated. Se separan disparos empty de error/timeout y si el DDL inicial era realmente restringido o completo; remove_restricted_only excluye los eventos cuyo DDL inicial ya era completo. Su matriz se conserva por separado. Quitar el respaldo sustituye la salida final por escalated.first.sql, sin corregirlo; el resto de turnos conserva su salida. Ag no tiene este escalado: su efecto es cero por construcción, no evidencia de inutilidad.",
    "fallback_comparison": "Aciertos/fallos del primero y del final, matriz EX primero→final, ganancias y pérdidas del respaldo en los turnos activados. Δ de quitarlo usa TODOS los turnos del estrato, con bootstrap pareado por diálogo 10000/2026; se informa también quitar solo los disparos por vacío. Sin ValueFixer.",
    "first_attempt_supplement": "Suplemento separado: usar el primer intento de cualquier configuración (escalated.first si existe, agentic.first en otro caso), eliminando también correcciones de Ag. No se denomina escalado a estas correcciones.",
    "history_atoms": "SqlElementExtractor contra el esquema real: átomos de tablas, columnas con rol, filtros (columna, operador, literal) y uniones. Se compara oro actual G, oro previo P y unión del oro anterior a t−1 O. Requiere parse correcto de todo el prefijo. No utiliza oro para generar SQL ni decide por EX.",
    "history_only_previous_proxy": "Coincidencias históricas H=G∩(P∪O). Proxy de dependencia solo del previo: H no vacío y G∩(O−P) vacío. La cota optimista cuenta fallos EX en ese grupo y supone repararlos todos. Se separa t≥3: en t=2 recortar a un turno no elimina historial y no puede atribuirse a ese recorte una reparación.",
    "history_risk_proxy": "Riesgo observable: aciertos EX con G∩(O−P) no vacío, es decir, átomos del oro que reaparecen desde un turno más antiguo y no están en el previo. Se muestra también sensibilidad usando solo átomos de filtros con valores. Una recurrencia de SQL no demuestra una referencia discursiva.",
    "history_bounds": "Las cotas son CONDICIONALES al proxy y a reparar/perder todos sus casos; no son cotas demostradas de un experimento de ventana. Las preguntas actuales pueden explicitar elementos antiguos y los datos no anotan dependencia conversacional. Se cuentan prefijos no analizables y se informa el límite trivial de todos los fallos. Los IC remuestrean el escenario hipotético fijado, no validan su hipótesis.",
    "binding": "Cota estructural condicional: fallos EX con tablas físicas distintas o conjunto de columnas calificadas distinto entre predicción y oro; roles no intervienen en esta comparación. Se cuentan diferencias por separado, unión sin duplicados y fallos con parsing incompleto. Cota ampliada = unión con los fallos no analizables, sin duplicados. No identifica causa ni garantiza reparación. Se acompaña selection_error y categorías de clasificar importados sin cambios.",
    "table_recall": "Tablas físicas del oro extraídas con sqlglot, excluyendo alias CTE. Recall micro=Σ|oro∩DDL inicial|/Σ|oro| y macro=media por turno; cobertura completa por turno. En Ag el DDL es completo. En Ag+E2 restricted.full_schema implica completo; en caso contrario se usan restricted.tables. Se informa el estrato realmente restringido por separado.",
    "missing_visible": "En fallos EX, tablas del oro ausentes del SQL final: se cuentan incidencias turno–tabla y turnos. Se distinguen las visibles en el DDL inicial y en el DDL que produjo la salida final (completo si hubo escalado). Tablas omitidas por el SQL pese a estar visibles no son fallos de recuperación del subesquema.",
    "sql_change": "Igualdad textual exacta del SQL final entre pares ag/base y g_ag/g_e2 alineados por (dialogue_index,turn), con desglose de EX. No implica diferencia semántica ni causalidad de E2 aislada: los historiales predichos son propios.",
}
LIMITS = [
    "No se regeneran historiales, prompts ni llamadas. Los contrafactuales conservan los turnos posteriores originales.",
    "No hay anotaciones de dependencia discursiva: las cotas de historial son proxies estructurales, no una prueba de que un turno necesite o no contexto remoto.",
    "Los cambios de tablas/columnas son una cota condicional de oportunidad, no un diagnóstico causal de vinculación; diferencias SQL pueden ser equivalentes y errores de lógica pueden coexistir.",
    "Los IC describen remuestreo de diálogos de estas muestras ya observadas; no son validación independiente de la selección S5.",
    "Los DDL se infieren de la traza de restricted y del código del escalado; no se dispone del texto completo de cada prompt almacenado. La ejecución final con esquema completo no demuestra que el modelo haya usado toda esa información.",
    "EX se reevalúa con score_turn, no comparando las primeras 100 filas guardadas. No se aplica búsqueda de valores en D; E estudió las reglas de respaldo encima de V0.",
]


def physical_tables(sql, schema):
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
        if tree is None:
            return None
        ctes = {n.alias.lower() for n in tree.find_all(exp.CTE)}
        names = {n.name.lower() for n in tree.find_all(exp.Table)} - ctes
        return names if names <= set(schema.tables) else None
    except sqlglot.errors.SqlglotError:
        return None


def atoms(elements, values_only=False):
    if elements.parse_status is not ParseStatus.OK:
        return None
    values = {("value", *v) for v in elements.values}
    if values_only:
        return values
    return (
        values
        | {("table", t) for t in elements.tables}
        | {("column", c, role.value) for c, roles in elements.columns.items() for role in roles}
        | {("join", *j) for j in elements.joins}
    )


def history_flags(current, previous, older):
    if current is None or previous is None or any(x is None for x in older):
        return None
    old = set().union(*older) if older else set()
    remote = current & (old - previous)
    shared = current & (old | previous)
    return bool(shared) and not remote, bool(remote)


def stats(records, before, after, ids):
    return compare(records, before, after, ids)


def run_analysis(run, records, scores, scorer):
    schemas, extractors, cached = {}, {}, {}
    original = [SimpleNamespace(sql=r.output.sql, ex=s) for r, s in zip(records, scores, strict=True)]
    no_fallback, no_empty, no_restricted, first_only = [], [], [], []
    details = []
    history = {}
    for i, r in enumerate(records):
        if r.db_id not in schemas:
            schemas[r.db_id] = get_schema(r.db_id, ROOTS[run])
            extractors[r.db_id] = SqlElementExtractor(schemas[r.db_id])
        schema = schemas[r.db_id]

        def extract(sql, db_id=r.db_id):
            key = db_id, sql
            if key not in cached:
                cached[key] = extractors[db_id].extract(sql)
            return cached[key]

        gold, predicted = extract(r.gold_sql), extract(r.output.sql)
        gt, pt = physical_tables(r.gold_sql, schema), physical_tables(r.output.sql, schema)
        trace = r.output.details["agentic"]
        event = trace.get("escalated")
        sub = r.output.details.get("restricted")
        if run in ("base", "g_e2"):
            require(sub is not None and {"full_schema", "tables"} <= sub.keys(), f"Traza restricted incompleta: {run}")
        restricted = sub is not None and not sub["full_schema"]
        visible = set(sub["tables"]) if restricted else set(schema.tables)
        require(visible <= set(schema.tables), f"Tabla de subesquema desconocida: {run}")
        require(
            r.output.details["schema_size"]
            == {"tables": len(visible), "columns": sum(len(schema.columns[t]) for t in visible)},
            f"Tamaño del DDL incompatible con la traza: {run}",
        )
        final_visible = set(schema.tables) if event else visible
        first = event["first"] if event else trace["first"]
        require({"sql", "ok", "n_rows"} <= first.keys(), f"Primer intento incompleto: {run}")
        first_ex = scores[i] if first["sql"] == r.output.sql else silent_score(scorer, r, first["sql"]).ex
        candidate = SimpleNamespace(sql=first["sql"], ex=first_ex)
        first_only.append(candidate)
        no_fallback.append(candidate if event else original[i])
        no_restricted.append(candidate if event and restricted else original[i])
        empty_event = bool(event and first["ok"] and first["n_rows"] == 0)
        no_empty.append(candidate if empty_event else original[i])
        prefix = history.setdefault(r.dialogue_index, [])
        require(len(prefix) == r.turn - 1, f"Prefijo de diálogo incompleto: {run}")
        flags = {}
        for kind, only_values in [("all_atoms", False), ("values_only", True)]:
            current = atoms(gold, only_values)
            flags[kind] = (
                history_flags(current, atoms(prefix[-1], only_values), [atoms(p, only_values) for p in prefix[:-1]])
                if prefix
                else None
            )
        prefix.append(gold)
        wrong = scores[i] == 0
        col_known = gold.parse_status is ParseStatus.OK and predicted.parse_status is ParseStatus.OK
        table_known = gt is not None and pt is not None
        table_diff = table_known and gt != pt
        col_diff = col_known and set(gold.columns) != set(predicted.columns)
        unknown_binding = not (table_known and col_known)
        missing = gt - pt if table_known and wrong else set()
        principal, categories, _ = clasificar(r, sub is not None)
        details.append(
            {
                "event": bool(event),
                "empty_event": empty_event,
                "error_event": bool(event and not first["ok"]),
                "restricted": restricted,
                "first_ex": first_ex,
                "final_ex": scores[i],
                "flags": flags,
                "wrong": wrong,
                "table_diff": wrong and table_diff,
                "column_diff": wrong and col_diff,
                "binding_union": wrong and (table_diff or col_diff),
                "binding_unknown": wrong and unknown_binding,
                "binding_union_or_unknown": wrong and (table_diff or col_diff or unknown_binding),
                "selection_error": selection_error(r, sub is not None),
                "categories": categories if wrong else set(),
                "principal": principal if wrong else None,
                "gold_tables_known": gt is not None,
                "gold_tables_n": len(gt) if gt is not None else 0,
                "gold_covered": len(gt & visible) if gt is not None else 0,
                "missing": len(missing),
                "missing_initial_visible": len(missing & visible),
                "missing_final_visible": len(missing & final_visible),
            }
        )
    result = {}
    for scope, ids in scope_indices(records).items():
        if scope not in MAIN_SCOPES:
            continue
        selected = [details[i] for i in ids]
        events = [d for d in selected if d["event"]]
        matrix = {
            f"{a}_to_{b}": sum(d["first_ex"] == a and d["final_ex"] == b for d in events)
            for a in (0, 1)
            for b in (0, 1)
        }
        fallback_data = {
            "applicable": run in ("base", "g_e2"),
            "turns": len(ids),
            "activated": len(events),
            "activated_pct": pct(len(events), len(ids)),
            "empty": sum(d["empty_event"] for d in events),
            "error": sum(d["error_event"] for d in events),
            "initial_restricted": sum(d["restricted"] for d in events),
            "initial_full": sum(not d["restricted"] for d in events),
            "matrix_first_to_final": matrix,
            "first_correct": sum(d["first_ex"] for d in events),
            "first_wrong": sum(1 - d["first_ex"] for d in events),
            "final_correct": sum(d["final_ex"] for d in events),
            "final_wrong": sum(1 - d["final_ex"] for d in events),
            "fallback_wins": matrix["0_to_1"],
            "fallback_losses": matrix["1_to_0"],
            "remove_all": stats(records, original, no_fallback, ids),
            "remove_empty_only": stats(records, original, no_empty, ids),
            "remove_restricted_only": stats(records, original, no_restricted, ids),
            "restricted_matrix_first_to_final": {
                f"{a}_to_{b}": sum(d["first_ex"] == a and d["final_ex"] == b for d in events if d["restricted"])
                for a in (0, 1)
                for b in (0, 1)
            },
            "first_attempt_without_any_repair_supplement": stats(records, original, first_only, ids),
        }
        hist = {}
        for kind in ("all_atoms", "values_only"):
            eligible = [i for i in ids if records[i].turn >= 2]
            known = [i for i in eligible if details[i]["flags"][kind] is not None]
            upper = [i for i in known if details[i]["wrong"] and details[i]["flags"][kind][0]]
            actionable = [i for i in upper if records[i].turn >= 3]
            risk = [i for i in known if not details[i]["wrong"] and details[i]["flags"][kind][1]]
            optimistic = [SimpleNamespace(sql=o.sql, ex=1 if i in actionable else o.ex) for i, o in enumerate(original)]
            adverse = [SimpleNamespace(sql=o.sql, ex=0 if i in risk else o.ex) for i, o in enumerate(original)]
            hist[kind] = {
                "eligible": len(eligible),
                "known": len(known),
                "unknown": len(eligible) - len(known),
                "failed_only_previous_proxy": len(upper),
                "failed_only_previous_t2": len(upper) - len(actionable),
                "actionable_upper_t_ge_3": len(actionable),
                "correct_remote_risk": len(risk),
                "all_failures_trivial_upper": sum(details[i]["wrong"] for i in eligible),
                "hypothetical_repair_all_actionable": stats(records, original, optimistic, ids),
                "hypothetical_lose_all_risk": stats(records, original, adverse, ids),
            }
        binding = {
            k: sum(d[k] for d in selected)
            for k in (
                "wrong",
                "table_diff",
                "column_diff",
                "binding_union",
                "binding_unknown",
                "binding_union_or_unknown",
                "selection_error",
                "missing",
                "missing_initial_visible",
                "missing_final_visible",
            )
        }
        binding.update(
            turns=len(ids),
            conditional_upper_pp=pct(binding["binding_union"], len(ids)),
            expanded_upper_pp=pct(binding["binding_union_or_unknown"], len(ids)),
            turns_missing=sum(d["missing"] > 0 for d in selected),
            turns_missing_but_visible_initial=sum(d["missing_initial_visible"] > 0 for d in selected),
            turns_missing_but_visible_final=sum(d["missing_final_visible"] > 0 for d in selected),
            principal_categories=dict(sorted(Counter(d["principal"] for d in selected if d["wrong"]).items())),
        )
        recall = {}
        for label, subset in [
            ("initial_all", selected),
            ("actually_restricted", [d for d in selected if d["restricted"]]),
        ]:
            known = [d for d in subset if d["gold_tables_known"] and d["gold_tables_n"]]
            total = sum(d["gold_tables_n"] for d in known)
            covered = sum(d["gold_covered"] for d in known)
            recall[label] = {
                "turns": len(subset),
                "known_nonempty_gold": len(known),
                "unknown_or_no_gold_tables": len(subset) - len(known),
                "gold_table_occurrences": total,
                "covered_occurrences": covered,
                "missing_occurrences": total - covered,
                "micro_recall_pct": pct(covered, total),
                "macro_recall_pct": round(
                    sum(100 * d["gold_covered"] / d["gold_tables_n"] for d in known) / len(known), 6
                )
                if known
                else None,
                "fully_covered_turns": sum(d["gold_covered"] == d["gold_tables_n"] for d in known),
            }
        result[scope] = {"fallback": fallback_data, "history": hist, "binding": binding, "schema_recall": recall}
    return result


def build():
    rows, provenance = load_c()
    scorers = make_metrics()
    checks, _executions, scores = sanity(rows, scorers)
    data = {
        "analysis": "D",
        "runs": C_RUNS,
        "provenance": provenance,
        "sanity": checks,
        "definitions": DEFINITIONS,
        "limitations": LIMITS,
        "contradictions": [],
    }
    if not all(s["at_least_99_pct"] for s in checks.values()):
        return {**data, "status": "stopped_sanity"}
    data["results"] = {}
    for run in C_RUNS:
        data["results"][run] = run_analysis(run, rows[run], scores[run], scorers[run])
        print(f"D: {run} completado", flush=True)
    data["sql_changes"] = {}
    for a, b in [("ag", "base"), ("g_ag", "g_e2")]:
        data["sql_changes"][a + "__" + b] = {}
        for scope, ids in scope_indices(rows[a]).items():
            if scope not in MAIN_SCOPES:
                continue
            changed = [i for i in ids if rows[a][i].output.sql != rows[b][i].output.sql]
            data["sql_changes"][a + "__" + b][scope] = {
                "turns": len(ids),
                "changed": len(changed),
                "changed_pct": pct(len(changed), len(ids)),
                "changed_matrix_ag_to_e2": {
                    f"{x}_to_{y}": sum(scores[a][i] == x and scores[b][i] == y for i in changed)
                    for x in (0, 1)
                    for y in (0, 1)
                },
            }
    prior = {
        k: json.loads((OUT / (stem + ".json")).read_text())
        for k, stem in [("A", "mapa"), ("B", "politicas"), ("C", "valores"), ("E", "arreglos")]
    }
    data["prior_evidence"] = {
        "A_criteria": prior["A"]["criteria"],
        "B_criteria": prior["B"]["criteria"],
        "C_criteria": prior["C"]["criteria"],
        "E_V3": {
            r: {mode: prior["E"]["results"][r]["V3"][mode]["t_ge_2"] for mode in ("final_sql", "flow")} for r in C_RUNS
        },
        "E_trust": prior["E"]["trust"],
    }
    paths = [
        SCRIPT,
        OUT / "arreglos.py",
        OUT / "valores.py",
        OUT / "mapa.py",
        Path("src/schema_agent/state/elements.py"),
        Path("src/schema_agent/fewshot/errors.py"),
        Path("src/schema_agent/context/views.py"),
        Path("src/schema_agent/agentic/expanded.py"),
    ]
    paths += [OUT / (s + ".json") for s in ["mapa", "politicas", "valores", "arreglos"]]
    paths += [Path(f"specs/007-valores-ejemplos/codex_cierre_{k}_informe.md") for k in "ABCE"]
    data.update(status="completed", source_hashes={str(p): digest(p) for p in paths})
    validate(data)
    return data


def validate(data):
    for scopes in data["results"].values():
        for row in scopes.values():
            f = row["fallback"]
            require(sum(f["matrix_first_to_final"].values()) == f["activated"], "Matriz incompleta")
            require(f["empty"] + f["error"] == f["activated"], "Disparos no particionados")
            require(
                f["remove_all"]["wins"] == f["fallback_losses"] and f["remove_all"]["losses"] == f["fallback_wins"],
                "Dirección del contrafactual incorrecta",
            )
            b = row["binding"]
            require(
                b["missing_initial_visible"] <= b["missing"] and b["missing_final_visible"] <= b["missing"],
                "Visibilidad inconsistente",
            )
            require(b["binding_union"] <= b["binding_union_or_unknown"] <= b["wrong"], "Cota inconsistente")
            for h in row["history"].values():
                require(h["known"] + h["unknown"] == h["eligible"], "Prefijos incompletos")
                require(
                    h["actionable_upper_t_ge_3"] + h["failed_only_previous_t2"] == h["failed_only_previous_proxy"],
                    "Cota de historial inconsistente",
                )
        for key in ["activated", "empty", "error", "fallback_wins", "fallback_losses"]:
            require(
                scopes["all"]["fallback"][key] == scopes["t1"]["fallback"][key] + scopes["t_ge_2"]["fallback"][key],
                "Estratos inconsistentes",
            )


def render(data):
    lines = [
        "# Análisis D — hechos de cierre MVP",
        "",
        "## Sanidad",
        "",
        *table(
            ["Run", "Turnos", "Acuerdo EX %"], [[r, s["turns"], s["agreement_pct"]] for r, s in data["sanity"].items()]
        ),
    ]
    if data["status"] != "completed":
        return "\n".join([*lines, "Se detuvo por sanidad inferior al umbral.", ""])
    lines += ["## Criterios operativos", "", *[f"- **{k}**: {v}" for k, v in data["definitions"].items()], ""]
    for scope in MAIN_SCOPES:
        lines += [f"## {SCOPES[scope]}", "", "### Respaldo a esquema completo", ""]
        lines += table(
            [
                "Run",
                "n",
                "Activado",
                "Vacío",
                "Error",
                "DDL restringido / completo",
                "Primero correcto / fallo",
                "Final correcto / fallo",
                "Ganancias respaldo",
                "Pérdidas respaldo",
                "Δ quitar pp",
                "IC inferior",
                "IC superior",
            ],
            [
                [
                    r,
                    f["turns"],
                    f["activated"],
                    f["empty"],
                    f["error"],
                    f"{f['initial_restricted']} / {f['initial_full']}",
                    f"{f['first_correct']} / {f['first_wrong']}",
                    f"{f['final_correct']} / {f['final_wrong']}",
                    f["fallback_wins"],
                    f["fallback_losses"],
                    f["remove_all"]["delta_pp"],
                    f["remove_all"]["delta_ci"]["low_pp"],
                    f["remove_all"]["delta_ci"]["high_pp"],
                ]
                for r in C_RUNS
                for f in [data["results"][r][scope]["fallback"]]
            ],
        )
        lines += table(
            ["Run", "Intervención", "Ganancias", "Pérdidas", "ΔEX pp", "IC inferior", "IC superior"],
            [
                [r, key, s["wins"], s["losses"], s["delta_pp"], s["delta_ci"]["low_pp"], s["delta_ci"]["high_pp"]]
                for r in C_RUNS
                for key in [
                    "remove_empty_only",
                    "remove_restricted_only",
                    "first_attempt_without_any_repair_supplement",
                ]
                for s in [data["results"][r][scope]["fallback"][key]]
            ],
        )
        lines += ["### Historial: cotas condicionales al proxy", ""]
        lines += table(
            [
                "Run",
                "Átomos",
                "Elegibles",
                "No analizables",
                "Fallos solo previo",
                "De ellos t=2",
                "Cota accionable t≥3",
                "Δ reparar cota pp",
                "IC inferior",
                "IC superior",
                "Aciertos riesgo remoto",
                "Δ perder riesgo pp",
            ],
            [
                [
                    r,
                    kind,
                    h["eligible"],
                    h["unknown"],
                    h["failed_only_previous_proxy"],
                    h["failed_only_previous_t2"],
                    h["actionable_upper_t_ge_3"],
                    h["hypothetical_repair_all_actionable"]["delta_pp"],
                    h["hypothetical_repair_all_actionable"]["delta_ci"]["low_pp"],
                    h["hypothetical_repair_all_actionable"]["delta_ci"]["high_pp"],
                    h["correct_remote_risk"],
                    h["hypothetical_lose_all_risk"]["delta_pp"],
                ]
                for r in C_RUNS
                for kind, h in data["results"][r][scope]["history"].items()
            ],
        )
        lines += ["### Vinculación y visibilidad", ""]
        lines += table(
            [
                "Run",
                "Fallos",
                "Diferencia tablas",
                "Diferencia columnas",
                "Unión",
                "Parsing incompleto",
                "Cota ampliada",
                "selection_error",
                "Cota unión pp",
                "Tablas omitidas",
                "Visibles DDL inicial",
                "Visibles DDL final",
                "Turnos con omisión",
            ],
            [
                [
                    r,
                    *[
                        b[k]
                        for k in [
                            "wrong",
                            "table_diff",
                            "column_diff",
                            "binding_union",
                            "binding_unknown",
                            "binding_union_or_unknown",
                            "selection_error",
                            "conditional_upper_pp",
                            "missing",
                            "missing_initial_visible",
                            "missing_final_visible",
                            "turns_missing",
                        ]
                    ],
                ]
                for r in C_RUNS
                for b in [data["results"][r][scope]["binding"]]
            ],
        )
        lines += table(
            [
                "Run",
                "Estrato DDL",
                "Turnos",
                "Oro analizable no vacío",
                "Tablas oro",
                "Cubiertas",
                "Faltantes",
                "Recall micro %",
                "Recall macro %",
                "Turnos cobertura completa",
            ],
            [
                [
                    r,
                    label,
                    *[
                        s[k]
                        for k in [
                            "turns",
                            "known_nonempty_gold",
                            "gold_table_occurrences",
                            "covered_occurrences",
                            "missing_occurrences",
                            "micro_recall_pct",
                            "macro_recall_pct",
                            "fully_covered_turns",
                        ]
                    ],
                ]
                for r in C_RUNS
                for label, s in data["results"][r][scope]["schema_recall"].items()
            ],
        )
        lines += [
            "### SQL cambiado entre Ag y Ag+E2",
            "",
            *table(
                ["Par", "Turnos", "SQL cambiado", "%", "Incorrecto→correcto", "Correcto→incorrecto"],
                [
                    [
                        pair,
                        s["turns"],
                        s["changed"],
                        s["changed_pct"],
                        s["changed_matrix_ag_to_e2"]["0_to_1"],
                        s["changed_matrix_ag_to_e2"]["1_to_0"],
                    ]
                    for pair, scopes in data["sql_changes"].items()
                    for s in [scopes[scope]]
                ],
            ),
        ]
    lines += [
        "## Evidencia previa",
        "",
        f"- A1 MVP-4: {fmt(data['prior_evidence']['A_criteria']['A1']['MVP-4']['value'])}; MVP-5: {fmt(data['prior_evidence']['A_criteria']['A1']['MVP-5']['value'])}.",
        f"- B1: {data['prior_evidence']['B_criteria']['B1']}; B2: {fmt(data['prior_evidence']['B_criteria']['B2'])}.",
        f"- C: {data['prior_evidence']['C_criteria']}.",
        "",
        "### E: V3 en t≥2, incremento pareado sobre V0",
        "",
        *table(
            [
                "Run",
                "Modo",
                "Δ total pp",
                "Ganancias adicionales",
                "Pérdidas adicionales",
                "Δ adicional pp",
                "IC inferior",
                "IC superior",
            ],
            [
                [
                    run,
                    mode,
                    row["against_stored"]["delta_pp"],
                    inc["wins"],
                    inc["losses"],
                    inc["delta_pp"],
                    inc["delta_ci"]["low_pp"],
                    inc["delta_ci"]["high_pp"],
                ]
                for run, modes in data["prior_evidence"]["E_V3"].items()
                for mode, row in modes.items()
                for inc in [row["against_V0"]]
            ],
        ),
        "",
        "## Límites",
        "",
        *[f"- {s}" for s in data["limitations"]],
        "",
    ]
    return "\n".join(lines)


def report(data, audit):
    if data["status"] != "completed":
        return (
            "# Informe D — análisis detenido\n\n"
            + render(data)
            + "\nNo se evaluó la propuesta S5 por sanidad insuficiente.\n"
        )
    lines = [
        "# Informe de Codex — análisis D",
        "",
        f"Se ejecutó `.venv/bin/python {SCRIPT} --verify` desde `artefacto/`, en {audit['seconds'][0]} s y {audit['seconds'][1]} s (límite: 600 s por ejecución).",
        "",
        "Artefactos: [hechos y tablas](../../resultados/exploracion/cierre_mvp/codex/d.md), [JSON](../../resultados/exploracion/cierre_mvp/codex/d.json), [script](../../resultados/exploracion/cierre_mvp/codex/d.py), [verificación](../../resultados/exploracion/cierre_mvp/codex/verificacion_D.json).",
        "",
        f"Ruff check y format: {fmt(audit['ruff_check'])}; JSON idéntico: {fmt(audit['json_identical'])}; Markdown idéntico: {fmt(audit['markdown_identical'])}; comprobaciones de comportamiento: {fmt(audit['behavior_checks'])}.",
        "",
        "## Hechos",
        "",
        *render(data).splitlines()[2:],
        "## Alcance",
        "",
        "Se leyeron únicamente los informes propios A, B, C y E y sus artefactos, además de los runs y el código indicados. No se llamaron modelos ni API, no se gastó, no se leyó .env, dev.json ni el análisis de Claude. No se modificaron fuentes, bases ni análisis anteriores; no se hizo commit. CoSQL se informa solo mediante agregados. No se detectaron contradicciones de cantidades o campos; Ag carece de escalado y se declara no aplicable.",
        "",
        "## Lectura de Codex",
        "",
        "Opinión; las calificaciones siguientes expresan la valoración de Codex, no un nuevo criterio estadístico.",
        "- **Añadir V3: la sostiene para una prueba S5 con umbrales congelados; confianza media.** E muestra beneficio incremental sobre V0, pero también pérdidas y caminos no simulables: no basta para dar por demostrada una incorporación sin perjuicio con historiales nuevos.",
        "- **Mantener el respaldo: la sostiene; confianza alta para conservarlo frente a eliminarlo, media para afirmar que deba quedar sin cambios.** D mide el efecto del escalado sin valores; E contradice las restricciones R1/R3 y no muestra ganancia EX adicional de R2. La interacción con V3 requiere validación conjunta.",
        "- **Vinculación explícita solo bajo no perjuicio: la sostiene como experimento; confianza media.** Las diferencias estructurales y las omisiones de tablas visibles dejan oportunidad, pero no demuestran que un enlazador la repare ni que deba añadirse ya.",
        "- **Historial acotado: no basta para descartarlo; confianza baja en ese descarte.** Dejarlo como última prioridad es defendible con confianza media: las cotas y el riesgo son proxies, t=2 no permite ahorrar historial y no se ha medido un recorte real.",
        "- **Cerrar MVP-4 y MVP-5 sin más iteraciones: la sostiene como decisión de alcance; confianza alta dentro de lo probado.** A1 falla en ambos y B no recupera una política validada; esto no demuestra que sus ideas generales sean imposibles de mejorar.",
        "- **Falta** una comprobación conjunta de no perjuicio con historiales reales, protocolos/umbrales congelados y criterios explícitos de EX, pérdidas y coste. **Sobra** interpretar cotas u oráculos como ganancias logradas o extender el fracaso de las variantes a toda la familia de métodos.",
        "- La decisión final sobre S5 y el cierre corresponde a la autora.",
        "",
    ]
    return "\n".join(lines)


def behavior_checks():
    a, b, c = ("table", "a"), ("table", "b"), ("table", "c")
    require(history_flags({a, b}, {a}, [{b}]) == (False, True), "Dependencia remota")
    require(history_flags({a, c}, {a}, [{a}]) == (True, False), "Solo previo")
    require(history_flags({c}, {a}, [{b}]) == (False, False), "Sin coincidencia histórica")
    require(history_flags({a}, None, []) is None, "Parsing desconocido")
    return True


def verify():
    durations, payloads = [], []
    for _ in range(2):
        start = perf_counter()
        subprocess.run(
            [".venv/bin/python", str(SCRIPT)],
            check=True,
            timeout=600,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        durations.append(round(perf_counter() - start, 6))
        payloads.append(tuple((OUT / f"d.{ext}").read_bytes() for ext in ("json", "md")))
    require(payloads[0] == payloads[1], "Resultados no reproducibles")
    for args in [["check", "--no-cache"], ["format", "--check", "--no-cache"]]:
        subprocess.run([".venv/bin/ruff", *args, str(SCRIPT)], check=True)
    audit = {
        "seconds": durations,
        "limit_seconds": 600,
        "under_limit": all(s < 600 for s in durations),
        "json_identical": True,
        "markdown_identical": True,
        "ruff_check": True,
        "ruff_format": True,
        "behavior_checks": behavior_checks(),
        "script_sha256": digest(SCRIPT),
        "json_sha256": digest(OUT / "d.json"),
    }
    data = json.loads(payloads[1][0])
    rendered = report(data, audit)
    for s in [*payloads[1], rendered.encode(), dump(audit).encode()]:
        require(b"/home/" not in s and b"/tmp/" not in s, "Ruta absoluta en salida")
    (OUT / "verificacion_D.json").write_text(dump(audit))
    REPORT.write_text(rendered)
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
    (OUT / "d.json").write_text(dump(data))
    (OUT / "d.md").write_text(render(json.loads((OUT / "d.json").read_text())))
    print(data["status"], flush=True)


if __name__ == "__main__":
    main()
