# ruff: noqa: E501  # Prosa y tablas Markdown generadas en español.
"""Análisis A sin red: ejecutar desde artefacto/; --verify comprueba dos ejecuciones."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from functools import cache
from pathlib import Path
from time import perf_counter
from typing import Any

# No se escriben caches de imports en src/ ni en el entorno virtual.
sys.dont_write_bytecode = True

import sqlglot  # noqa: E402
from sqlglot import exp  # noqa: E402
from sqlglot.errors import ParseError, TokenError  # noqa: E402

from schema_agent.cli import _inherit_pair_data  # noqa: E402
from schema_agent.fewshot.errors import ORDEN, clasificar, componentes, enmascarar, selection_error  # noqa: E402
from schema_agent.gate.stats import PairedBootstrap, Ratio  # noqa: E402
from schema_agent.inherit.heritage import overinherited, underinherited  # noqa: E402
from schema_agent.inherit.report import public_data  # noqa: E402
from schema_agent.scale.ratio import turn_input_tokens  # noqa: E402

OUT = Path("resultados/exploracion/cierre_mvp/codex")
REPORT = Path("specs/007-valores-ejemplos/codex_cierre_A_informe.md")
SCRIPT = OUT / "mapa.py"
RUNS = {
    "ag": "20261202-175141_A-min_train_s2026",
    "base": "20261203-234615_A-min-estado-col_train_s2026",
    "r1": "20261209-002631_A-min-estado-col-r1_train_s2026",
    "r2": "20261208-234111_A-min-estado-col-r2_train_s2026",
    "r3": "20261209-015007_A-min-estado-col-r3_train_s2026",
    "ej1": "20261209-104114_A-min-estado-col-ej1_train_s2026",
    "ej2": "20261209-110803_A-min-estado-col-ej2_train_s2026",
    "ej3": "20261209-114205_A-min-estado-col-ej3_train_s2026",
}
MVPS = {"MVP-4": ["r1", "r2", "r3"], "MVP-5": ["ej1", "ej2", "ej3"]}
VARIANTS = [v for vs in MVPS.values() for v in vs]
SEVEN = ["base", *VARIANTS]
SCOPES = {"t_ge_2": "t ≥ 2", "t1": "turno 1", "all": "todos", "t2": "turno 2", "t3": "turno 3", "t_ge_4": "t ≥ 4"}
MAIN_SCOPES = ["t_ge_2", "t1", "all"]
MECHANISMS = {
    "more_conditions": "más condiciones",
    "fewer_conditions": "menos condiciones",
    "more_selected_columns": "más expresiones SELECT",
    "fewer_selected_columns": "menos expresiones SELECT",
    "different_tables": "tablas distintas",
    "added_distinct": "DISTINCT añadido",
    "added_aggregation_or_grouping": "agregación o GROUP BY añadido",
    "changed_literal_only": "solo literales según enmascarar",
    "other": "otros",
}


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def pct(n: int | float, d: int) -> float | None:
    return round(100 * n / d, 6) if d else None


def count_rate(n: int, d: int) -> dict:
    return {"count": n, "denominator": d, "pct": pct(n, d)}


def dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scope_keys(keys: list) -> dict:
    return {
        "t_ge_2": [k for k in keys if k[1] >= 2],
        "t1": [k for k in keys if k[1] == 1],
        "all": keys,
        "t2": [k for k in keys if k[1] == 2],
        "t3": [k for k in keys if k[1] == 3],
        "t_ge_4": [k for k in keys if k[1] >= 4],
    }


def raw_check(run_id: str, key: str) -> dict:
    path = Path("runs") / run_id
    require(path.joinpath("run.json").is_file(), f"Falta run.json: {run_id}")
    require(path.joinpath("turns.jsonl").is_file(), f"Falta turns.jsonl: {run_id}")
    rows = [json.loads(line) for line in path.joinpath("turns.jsonl").read_text().splitlines()]
    require(len(rows) == 780, f"Cantidad distinta de 780: {run_id}")
    required = {
        "dialogue_index",
        "db_id",
        "turn",
        "input",
        "output",
        "gold_sql",
        "execution",
        "status",
        "qm",
        "ex",
        "turn_group",
    }
    for r in rows:
        require(required <= r.keys(), f"Faltan campos de turno: {run_id}")
        require({"ok", "rows", "error", "timed_out"} <= r["execution"].keys(), f"Falta ejecución: {run_id}")
        require({"sql", "details", "llm_calls"} <= r["output"].keys(), f"Falta salida: {run_id}")
        require({"question", "previous_predicted_sql"} <= r["input"].keys(), f"Falta entrada: {run_id}")
        details = r["output"]["details"]
        require({"agentic", "schema_size"} <= details.keys(), f"Faltan detalles: {run_id}")
        require({"first", "correction", "final_sql", "reason"} <= details["agentic"].keys(), f"Falta flujo: {run_id}")
        if key != "ag":
            require({"state", "restricted"} <= details.keys(), f"Falta estado o restricción: {run_id}")
        if key in MVPS["MVP-4"]:
            require("inherit" in details, f"Falta inherit: {run_id}")
        if key in MVPS["MVP-5"]:
            require("fewshot" in details, f"Falta fewshot: {run_id}")
        require(all("input_tokens" in c for c in r["output"]["llm_calls"]), f"Faltan tokens: {run_id}")
        require(r["ex"] in (0, 1), f"EX no binario: {run_id}")
    return {"run_json_sha256": digest(path / "run.json"), "turns_jsonl_sha256": digest(path / "turns.jsonl")}


def load_runs(repeats: list[str]) -> tuple:
    require(len(repeats) == len(set(repeats)), "Repetición duplicada")
    for rid in repeats:
        require(bool(re.fullmatch(r"[A-Za-z0-9_-]+", rid)), "--repeat debe ser un identificador de ejecución")
        require(rid not in RUNS.values(), "--repeat debe ser una ejecución adicional")
    ids = {**RUNS, **{f"repeat_{i + 1}": rid for i, rid in enumerate(sorted(repeats))}}
    provenance = {key: raw_check(rid, key) for key, rid in ids.items()}
    args = argparse.Namespace(
        runs_dir="runs",
        level=None,
        data_root=None,
        pair=[(RUNS["base"], rid) for key, rid in ids.items() if key != "base"],
    )
    pairs = _inherit_pair_data(args)
    loaded = {"base": pairs[0][0]}
    loaded.update({key: pair[1] for key, pair in zip((k for k in ids if k != "base"), pairs, strict=True)})
    base = loaded["base"]
    records = {key: {(r.dialogue_index, r.turn): r for r in item.records} for key, item in loaded.items()}
    keys = sorted(records["base"])
    require(len({k[0] for k in keys}) == 225, "Cantidad distinta de 225 diálogos")
    for key, item in loaded.items():
        require(len(records[key]) == len(item.records) == 780, f"Turnos duplicados o incompletos: {key}")
        require(sorted(records[key]) == keys, f"Claves diferentes: {key}")
        require(item.run.state == "completed", f"Ejecución incompleta: {key}")
        require(item.run.sample == base.run.sample and item.run.sample["split"] == "train", f"Otra muestra: {key}")
        require(
            (item.run.model, item.run.model_version) == (base.run.model, base.run.model_version), f"Otro modelo: {key}"
        )
        require(public_data(item.run.data) == public_data(base.run.data), f"Otra raíz de datos: {key}")
        expected_config = "A-min" if key == "ag" else "A-min-estado-col" + (f"-{key}" if key in VARIANTS else "")
        require(item.run.config == expected_config, f"Configuración inesperada: {key}")
        if key.startswith("repeat_"):
            for field in ("config_version", "prompt_sha256", "params_sha256", "decoding", "eval_code"):
                require(
                    getattr(item.run, field) == getattr(base.run, field), f"Repetición incompatible ({field}): {key}"
                )
        for k, r in records[key].items():
            b = records["base"][k]
            require(r.run_id == ids[key], f"run_id interno distinto: {key}")
            require(
                (r.db_id, r.gold_sql, r.input["question"]) == (b.db_id, b.gold_sql, b.input["question"]),
                f"Contenido distinto: {key}",
            )
            require(k[1] == 1 or (k[0], k[1] - 1) in records[key], f"Turno previo ausente: {key}")
            require(len(r.input["previous_predicted_sql"]) == k[1] - 1, f"Historial incompleto: {key}")
            require(r.output.sql == r.output.details["agentic"]["final_sql"], f"SQL final inconsistente: {key}")
    return ids, loaded, records, keys, provenance


@cache
def sql_features(sql: str) -> dict | None:
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except (ParseError, TokenError):
        return None
    if tree is None or not isinstance(tree, exp.Query):
        return None
    c = componentes(sql)
    selects = list(tree.find_all(exp.Select))
    conditions = 0
    for where in tree.find_all(exp.Where):
        conditions += len(list(where.this.flatten())) if isinstance(where.this, exp.And) else 1
    return {
        "conditions": len(c["where"]) if c else conditions,
        "select": len(c["select"]) if c else sum(len(s.expressions) for s in selects),
        "tables": c["tablas"] if c else {t.name.lower() for t in tree.find_all(exp.Table)},
        "distinct": sum(s.args.get("distinct") is not None for s in selects),
        "aggregation": sum(1 for _ in tree.find_all(exp.AggFunc)),
        "grouping": sum(1 for _ in tree.find_all(exp.Group)),
        "masked": enmascarar(sql),
    }


def mechanism(before: str, after: str) -> tuple[list[str], bool]:
    """Only predicted SQL enters this function; no gold or question is inspected."""
    a, b = sql_features(before), sql_features(after)
    if a is None or b is None:
        return ["other"], True
    tags = []
    for field, more, fewer in (
        ("conditions", "more_conditions", "fewer_conditions"),
        ("select", "more_selected_columns", "fewer_selected_columns"),
    ):
        if b[field] > a[field]:
            tags.append(more)
        elif b[field] < a[field]:
            tags.append(fewer)
    if a["tables"] != b["tables"]:
        tags.append("different_tables")
    if b["distinct"] > a["distinct"]:
        tags.append("added_distinct")
    if b["aggregation"] > a["aggregation"] or b["grouping"] > a["grouping"]:
        tags.append("added_aggregation_or_grouping")
    am, bm = a["masked"], b["masked"]
    if am and bm and am[0] == bm[0] and am[1] != bm[1]:
        tags.append("changed_literal_only")
    return tags or ["other"], False


def comparison(before: str, after: str, records: dict, categories: dict, scopes: dict) -> dict:
    result = {"before": before, "after": after, "scopes": {}}
    for scope, keys in scopes.items():
        wins = [k for k in keys if records[before][k].ex == 0 and records[after][k].ex == 1]
        losses = [k for k in keys if records[before][k].ex == 1 and records[after][k].ex == 0]
        wc, lc = Counter(categories[before][k] for k in wins), Counter(categories[after][k] for k in losses)
        cats = {
            cat: {
                "wins": wc[cat],
                "losses": lc[cat],
                "net": wc[cat] - lc[cat],
                "net_pp": pct(wc[cat] - lc[cat], len(keys)),
            }
            for cat in ORDEN
        }
        require(sum(x["net"] for x in cats.values()) == len(wins) - len(losses), "Partición de categorías inválida")
        result["scopes"][scope] = {
            "turns": len(keys),
            "wins": len(wins),
            "losses": len(losses),
            "net": len(wins) - len(losses),
            "net_pp": pct(len(wins) - len(losses), len(keys)),
            "by_category": cats,
        }
    return result


def target_stats(variant: str, mvp: str, keys: list, records: dict, targets: dict) -> dict:
    bt, vt = targets["base"][mvp], targets[variant][mvp]
    baseline_targets = [k for k in keys if bt[k]]
    wins = [k for k in keys if not records["base"][k].ex and records[variant][k].ex]
    losses = [k for k in keys if records["base"][k].ex and not records[variant][k].ex]
    target_wins = sum(bt[k] for k in wins)
    target_losses = sum(vt[k] for k in losses)
    new_target = [k for k in keys if not bt[k] and vt[k]]
    correct = sum(records["base"][k].ex for k in keys)
    net = target_wins - target_losses
    outside = len(losses) - target_losses
    return {
        "baseline_target": len(baseline_targets),
        "fixed": count_rate(target_wins, len(baseline_targets)),
        "baseline_correct": correct,
        "broken": count_rate(len(losses), correct),
        "target_persists": sum(vt[k] for k in baseline_targets),
        "target_disappears_but_still_wrong": sum(not vt[k] and not records[variant][k].ex for k in baseline_targets),
        "new_target_errors": len(new_target),
        "new_target_from_correct": target_losses,
        "new_target_from_other_error": len(new_target) - target_losses,
        "target_wins": target_wins,
        "target_losses": target_losses,
        "target_net": net,
        "outside_target_losses": outside,
        "positive_target_net": net > 0,
        "outside_losses_le_target_wins": outside <= target_wins,
        "a1_variant": net > 0 and outside <= target_wins,
    }


def stability(keys: list, records: dict, categories: dict) -> dict:
    counts = {k: sum(records[v][k].ex for v in SEVEN) for k in keys}
    wrong = [k for k, n in counts.items() if n == 0]
    mixed = [k for k, n in counts.items() if 0 < n < len(SEVEN)]
    by_run = {v: dict(sorted(Counter(categories[v][k] for k in wrong).items())) for v in SEVEN}
    return {
        "turns": len(keys),
        "correct_all": sum(n == len(SEVEN) for n in counts.values()),
        "wrong_all": len(wrong),
        "mixed": len(mixed),
        "wrong_all_by_baseline_category": by_run["base"],
        "wrong_all_by_run_category": by_run,
        "wrong_all_same_category": sum(len({categories[v][k] for v in SEVEN}) == 1 for k in wrong),
        "mixed_correct_count": {str(n): sum(counts[k] == n for k in mixed) for n in range(1, len(SEVEN))},
    }


def flow(keys: list, rows: dict) -> dict:
    selected = [rows[k] for k in keys]
    n = len(selected)
    ds = [r.output.details["agentic"] for r in selected]
    return {
        "turns": n,
        "correct": sum(r.ex for r in selected),
        "ex_pct": pct(sum(r.ex for r in selected), n),
        "escalated": count_rate(sum("escalated" in d for d in ds), n),
        "correction_attempted": count_rate(sum(d["correction"] is not None for d in ds), n),
        "correction_selected": count_rate(sum(d["reason"] == "corrected" for d in ds), n),
        "mean_input_tokens": round(sum(turn_input_tokens(r) for r in selected) / n, 6) if n else None,
        "execution_errors": count_rate(sum(not r.execution.ok for r in selected), n),
        "empty_results": count_rate(sum(r.execution.ok and not r.execution.rows for r in selected), n),
    }


def oracle(members: list[str], scopes: dict, records: dict, bootstrap: PairedBootstrap) -> dict:
    result = {"members": members, "scopes": {}}
    for scope in MAIN_SCOPES:
        keys = scopes[scope]
        hits = {k: max(records[v][k].ex for v in members) for k in keys}
        dialogues = sorted({k[0] for k in keys})
        pairs = []
        for dialogue in dialogues:
            dk = [k for k in keys if k[0] == dialogue]
            pairs.append(
                (Ratio(sum(records["base"][k].ex for k in dk), len(dk)), Ratio(sum(hits[k] for k in dk), len(dk)))
            )
        correct = sum(hits.values())
        errors = sum(1 - records["base"][k].ex for k in keys)
        repaired = correct - sum(records["base"][k].ex for k in keys)
        interval = bootstrap.interval(pairs).to_dict()
        require(abs(interval["diff_pp"] - 100 * repaired / len(keys)) <= 0.000051, "Delta de oráculo inconsistente")
        result["scopes"][scope] = {
            "turns": len(keys),
            "correct": correct,
            "ex_pct": pct(correct, len(keys)),
            "baseline_errors": errors,
            "repaired": repaired,
            "repaired_error_pct": pct(repaired, errors),
            "residual_errors": len(keys) - correct,
            "delta_vs_base": interval,
        }
    return result


def build(repeats: list[str]) -> dict:
    ids, loaded, records, keys, provenance = load_runs(repeats)
    scopes = scope_keys(keys)
    categories = {v: {k: clasificar(r, v != "ag")[0] for k, r in rs.items() if r.ex == 0} for v, rs in records.items()}
    targets = {
        v: {
            "MVP-4": {k: overinherited(r) or underinherited(r, rs.get((k[0], k[1] - 1))) for k, r in rs.items()},
            "MVP-5": {k: selection_error(r, v != "ag") for k, r in rs.items()},
        }
        for v, rs in records.items()
    }
    pairs = {v: comparison("base", v, records, categories, scopes) for v in VARIANTS}
    pairs["state_vs_ag"] = comparison("ag", "base", records, categories, scopes)
    repeat_keys = [k for k in ids if k.startswith("repeat_")]
    noise = {v: comparison("base", v, records, categories, scopes) for v in repeat_keys} if repeat_keys else None
    target = {
        v: {s: target_stats(v, mvp, ks, records, targets) for s, ks in scopes.items()}
        for mvp, vs in MVPS.items()
        for v in vs
    }
    wins = {v: {k for k in keys if records["base"][k].ex == 0 and records[v][k].ex == 1} for v in VARIANTS}
    losses = {v: {k for k in keys if records["base"][k].ex == 1 and records[v][k].ex == 0} for v in VARIANTS}
    overlap = {}
    for scope, ks in scopes.items():
        selected = set(ks)
        within = {}
        for mvp, vs in MVPS.items():
            within[mvp] = {}
            for label, sets in (("wins", wins), ("losses", losses)):
                multiplicities = Counter(k for v in vs for k in sets[v] & selected)
                within[mvp][label] = {
                    "exactly": {str(i): sum(n == i for n in multiplicities.values()) for i in (1, 2, 3)},
                    "union": len(multiplicities),
                }
            within[mvp]["a2"] = {
                v: count_rate(
                    len(losses[v] & set.union(*(losses[u] for u in vs if u != v)) & selected), len(losses[v] & selected)
                )
                for v in vs
            }
        across = {}
        for label, sets in (("wins", wins), ("losses", losses)):
            left = set.union(*(sets[v] for v in MVPS["MVP-4"])) & selected
            right = set.union(*(sets[v] for v in MVPS["MVP-5"])) & selected
            across[label] = {
                "both_mvps": len(left & right),
                "only_mvp4": len(left - right),
                "only_mvp5": len(right - left),
                "either_mvp": len(left | right),
            }
        overlap[scope] = {"within": within, "across": across}
    criteria = {"A1": {}, "A2": {v: overlap["t_ge_2"]["within"][mvp]["a2"][v] for mvp, vs in MVPS.items() for v in vs}}
    for mvp, vs in MVPS.items():
        best = max(vs, key=lambda v: target[v]["t_ge_2"]["target_net"])
        best_ex = max(vs, key=lambda v: sum(records[v][k].ex for k in scopes["t_ge_2"]))
        row = target[best]["t_ge_2"]
        criteria["A1"][mvp] = {
            "best_variant": best,
            "best_by": "maximum_target_net_t_ge_2_then_list_order",
            **{
                field: row[field]
                for field in (
                    "target_wins",
                    "target_losses",
                    "target_net",
                    "outside_target_losses",
                    "positive_target_net",
                    "outside_losses_le_target_wins",
                )
            },
            "value": row["a1_variant"],
            "best_ex_variant": best_ex,
            "best_ex_variant_value": target[best_ex]["t_ge_2"]["a1_variant"],
            "any_variant_value": any(target[v]["t_ge_2"]["a1_variant"] for v in vs),
        }
    mechanisms = {}
    for v in VARIANTS:
        events = {
            label: {k: mechanism(records["base"][k].output.sql, records[v][k].output.sql) for k in sets[v]}
            for label, sets in (("wins", wins), ("losses", losses))
        }
        mechanisms[v] = {}
        for scope, ks in scopes.items():
            selected = set(ks)
            mechanisms[v][scope] = {}
            for label, changes in events.items():
                subset = [change for k, change in changes.items() if k in selected]
                counts = Counter(tag for tags, _ in subset for tag in tags)
                mechanisms[v][scope][label] = {
                    "turns": len(subset),
                    "unparseable_or_not_query": sum(failed for _, failed in subset),
                    "counts": {tag: counts[tag] for tag in MECHANISMS},
                }
    bootstrap = PairedBootstrap(resamples=10_000, seed=2026)
    members = {f"base_plus_{v}": ["base", v] for v in VARIANTS}
    members.update(
        {
            "base_plus_mvp4": ["base", *MVPS["MVP-4"]],
            "base_plus_mvp5": ["base", *MVPS["MVP-5"]],
            "all_seven": SEVEN,
            "all_eight_with_ag": list(RUNS),
        }
    )
    ceilings = {name: oracle(vs, scopes, records, bootstrap) for name, vs in members.items()}
    stable = {s: stability(ks, records, categories) for s, ks in scopes.items()}
    for s in MAIN_SCOPES:
        require(
            ceilings["all_seven"]["scopes"][s]["residual_errors"] == stable[s]["wrong_all"],
            "Estabilidad y oráculo discrepan",
        )
    return {
        "analysis": "A",
        "exploratory": True,
        "runs": ids,
        "input_hashes": provenance,
        "sample": {
            "dialogues": len({k[0] for k in keys}),
            "turns": len(keys),
            "scopes": {s: len(ks) for s, ks in scopes.items()},
            "sha256": loaded["base"].run.sample["sha256"],
            "split": "train",
        },
        "definitions": {
            "outcome": "Ganancia: EX base=0 y variante=1; pérdida: EX base=1 y variante=0. Referencia de estado: ag→base.",
            "categories": "clasificar(record, con_subesquema); para ganancias se clasifica el error anterior; para pérdidas, el posterior. Cada net_pp usa todos los turnos del estrato, no solo los errores de la categoría.",
            "target": "MVP-4: overinherited OR underinherited, con el turno previo de la misma ejecución. MVP-5: selection_error. Ambas funciones restringen a errores en t≥2. Corregido significa EX=1, no solo cambio de categoría.",
            "new_target": "Error objetivo en variante y ausencia de error objetivo en base; incluye transiciones desde otro error y desde un acierto, informadas por separado.",
            "A1": "Se elige el mayor saldo de ganancias−pérdidas objetivo en t≥2, con desempate por orden r1,r2,r3 o ej1,ej2,ej3. Pérdida objetivo: error objetivo en la variante. A1=(saldo>0) AND (pérdidas fuera del objetivo≤ganancias objetivo). Se informa también la elección por mayor EX y el criterio por cada variante.",
            "A2": "Fracción de las pérdidas de cada variante compartidas con al menos otra variante de su MVP. No se fija umbral booleano porque el handoff no lo especifica.",
            "stability": "Siete ejecuciones Ag+E2. Los errores persistentes se atribuyen a la categoría de base; también se muestra su categoría en cada ejecución.",
            "oracle": "Selección con gold por turno entre resultados almacenados; no es una política ejecutable. Se añade el techo de las ocho salidas, incluido ag, para responder la pregunta general.",
            "mechanisms": "Etiquetas no excluyentes, calculadas solo entre SQL predichos; otros es residual. Condiciones y SELECT se cuentan con componentes; para consultas compuestas se suman WHERE (AND aplanado) y SELECT del AST. HAVING y ON no cuentan como condiciones. Un aumento de nodos de agregación, GROUP BY o DISTINCT cuenta como añadido. Solo literales usa enmascarar, que elimina calificadores y alias; no implica identidad textual. SQL no analizable o ajeno a Query se cuenta en otros y se informa aparte.",
            "flow": "Escalado: presencia de agentic.escalated. Corrección intentada: correction no nulo; seleccionada: reason=corrected. Tokens: turn_input_tokens (todas las llamadas registradas, sin reintentos). Error final: execution.ok falso. Vacío final: execution.ok verdadero y rows vacío. Tasas sobre todos los turnos del estrato.",
            "optional_fields": "escalated es un evento condicional y su ausencia significa que no hubo escalado; ag no usa state/restricted. No se imputan campos de módulos ausentes a configuraciones sin ese módulo.",
            "bootstrap": {
                "class": "schema_agent.gate.stats.PairedBootstrap",
                "resamples": 10_000,
                "seed": 2026,
                "level": 0.95,
                "unit": "diálogo",
                "estimand": "diferencia de proporciones agregadas de turnos; no promedio de porcentajes por diálogo",
            },
            "null": "Denominador cero o suelo de ruido no disponible; no se imputa cero.",
        },
        "comparisons": pairs,
        "target_hit_rate": target,
        "overlap": overlap,
        "stability": stable,
        "ceilings": ceilings,
        "mechanisms": mechanisms,
        "flow": {v: {s: flow(ks, records[v]) for s, ks in scopes.items()} for v in ids},
        "noise_floor": noise,
        "criteria": criteria,
        "validation": {
            "same_780_keys": True,
            "same_questions_gold_db": True,
            "all_completed_train": True,
            "category_partition": True,
            "oracle_matches_stability": True,
            "contradictions": [],
        },
        "limitations": [
            "Sin repeticiones de base no se separa la variación entre ejecuciones del efecto de los módulos."
            if not repeat_keys
            else "Las repeticiones aportan una referencia empírica de variación de base, sin identificar por sí solas causas.",
            "Las ejecuciones conservan historiales predichos propios. Los cruces y techos mezclan resultados sin regenerar el historial de una política combinada.",
            "EX y las categorías son las medidas almacenadas o las heurísticas importadas; las diferencias de SQL describen cambios y no establecen causalidad.",
            "Los intervalos describen remuestreo de diálogos de esta muestra de ajuste; no constituyen validación de selección de variantes o de reglas.",
        ],
    }


def fmt(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return f"{value:.4f}" if isinstance(value, float) else str(value)


def table(headers: list[str], rows: list[list]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *("| " + " | ".join(fmt(x) for x in row) + " |" for row in rows),
        "",
    ]


def criteria_markdown(data: dict) -> list[str]:
    lines = ["## Criterios preestablecidos", "", data["definitions"]["A1"], ""]
    lines += table(
        [
            "MVP",
            "Variante",
            "Ganancias objetivo",
            "Pérdidas objetivo",
            "Saldo objetivo",
            "Pérdidas fuera",
            "A1",
            "Mejor EX",
            "A1 por mejor EX",
        ],
        [
            [
                m,
                r["best_variant"],
                r["target_wins"],
                r["target_losses"],
                r["target_net"],
                r["outside_target_losses"],
                r["value"],
                r["best_ex_variant"],
                r["best_ex_variant_value"],
            ]
            for m, r in data["criteria"]["A1"].items()
        ],
    )
    lines += [data["definitions"]["A2"], ""]
    lines += table(
        ["Variante", "Pérdidas compartidas t ≥ 2", "Pérdidas t ≥ 2", "A2 %"],
        [[v, r["count"], r["denominator"], r["pct"]] for v, r in data["criteria"]["A2"].items()],
    )
    return lines


def markdown(data: dict) -> str:
    lines = [
        "# Análisis A: mapa conjunto de errores",
        "",
        "Se informa un análisis exploratorio de resultados almacenados. La decisión corresponde a la autora.",
        "",
    ]
    lines += table(["Ejecución", "Identificador"], [[k, f"`{v}`"] for k, v in data["runs"].items()])
    s = data["sample"]
    lines += [
        f"Se verifican {s['turns']} claves compartidas en {s['dialogues']} diálogos de SParC train. Huella de muestra: `{s['sha256']}`.",
        "",
        "## Definiciones y denominadores",
        "",
    ]
    for name, value in data["definitions"].items():
        if name != "bootstrap":
            lines += [f"- **{name}**: {value}"]
    boot = data["definitions"]["bootstrap"]
    lines += [
        "",
        f"Bootstrap: {boot['resamples']} remuestras, semilla {boot['seed']}, nivel {boot['level']}; unidad: {boot['unit']}; {boot['estimand']}.",
        "",
    ]
    lines += criteria_markdown(data)
    lines += ["## EX y efectos de flujo", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", ""]
        lines += table(
            [
                "Run",
                "n",
                "Aciertos",
                "EX %",
                "Escalados n / %",
                "Corrección intentada n / %",
                "Corrección elegida n / %",
                "Tokens entrada / turno",
                "Errores n / %",
                "Vacíos n / %",
            ],
            [
                [
                    v,
                    r[scope]["turns"],
                    r[scope]["correct"],
                    r[scope]["ex_pct"],
                    *[
                        f"{r[scope][f]['count']} / {fmt(r[scope][f]['pct'])}"
                        for f in ("escalated", "correction_attempted", "correction_selected")
                    ],
                    r[scope]["mean_input_tokens"],
                    *[
                        f"{r[scope][f]['count']} / {fmt(r[scope][f]['pct'])}"
                        for f in ("execution_errors", "empty_results")
                    ],
                ]
                for v, r in data["flow"].items()
            ],
        )
    lines += ["## Ganancias y pérdidas frente a base; referencia ag→base", ""]
    comparisons = {**data["comparisons"], **(data["noise_floor"] or {})}
    for name, pair in comparisons.items():
        lines += [f"### {name}: {pair['before']} → {pair['after']}", ""]
        lines += table(
            ["Estrato", "n", "Ganancias", "Pérdidas", "Saldo", "ΔEX pp"],
            [
                [SCOPES[s], r["turns"], r["wins"], r["losses"], r["net"], r["net_pp"]]
                for s in SCOPES
                for r in [pair["scopes"][s]]
            ],
        )
        lines += table(
            ["Estrato", "Categoría principal", "Ganancias", "Pérdidas", "Saldo", "Aporte neto pp"],
            [
                [SCOPES[s], c, r["wins"], r["losses"], r["net"], r["net_pp"]]
                for s in SCOPES
                for c, r in pair["scopes"][s]["by_category"].items()
            ],
        )
    lines += ["## Acierto del objetivo", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", ""]
        lines += table(
            [
                "Variante",
                "Errores objetivo base",
                "Corregidos n / %",
                "Aciertos base",
                "Rotos n / %",
                "Nuevos objetivo",
                "Desde acierto",
                "Desde otro error",
                "Objetivo desaparece, EX sigue 0",
                "A1 variante",
            ],
            [
                [
                    v,
                    r[scope]["baseline_target"],
                    f"{r[scope]['fixed']['count']} / {fmt(r[scope]['fixed']['pct'])}",
                    r[scope]["baseline_correct"],
                    f"{r[scope]['broken']['count']} / {fmt(r[scope]['broken']['pct'])}",
                    r[scope]["new_target_errors"],
                    r[scope]["new_target_from_correct"],
                    r[scope]["new_target_from_other_error"],
                    r[scope]["target_disappears_but_still_wrong"],
                    r[scope]["a1_variant"],
                ]
                for v, r in data["target_hit_rate"].items()
            ],
        )
    lines += ["## Solapamiento dentro y entre MVP", ""]
    for scope in MAIN_SCOPES:
        overlap = data["overlap"][scope]
        lines += [f"### {SCOPES[scope]}", ""]
        lines += table(
            ["MVP", "Resultado", "Solo una variante", "Exactamente dos", "Las tres", "Unión"],
            [
                [
                    m,
                    "ganancias" if event == "wins" else "pérdidas",
                    *[r[event]["exactly"][str(i)] for i in (1, 2, 3)],
                    r[event]["union"],
                ]
                for m, r in overlap["within"].items()
                for event in ("wins", "losses")
            ],
        )
        lines += table(
            ["Resultado", "Ambos MVP", "Solo MVP-4", "Solo MVP-5", "Unión"],
            [
                [
                    "ganancias" if e == "wins" else "pérdidas",
                    r["both_mvps"],
                    r["only_mvp4"],
                    r["only_mvp5"],
                    r["either_mvp"],
                ]
                for e, r in overlap["across"].items()
            ],
        )
        lines += table(
            ["Variante", "Pérdidas compartidas", "Pérdidas", "A2 %"],
            [[v, r["count"], r["denominator"], r["pct"]] for m in MVPS for v, r in overlap["within"][m]["a2"].items()],
        )
    lines += ["## Estabilidad en las siete ejecuciones Ag+E2", ""]
    lines += table(
        [
            "Estrato",
            "n",
            "Siempre correcto",
            "Siempre incorrecto",
            "Mixto",
            "Errores persistentes con categoría idéntica",
        ],
        [
            [SCOPES[s], r["turns"], r["correct_all"], r["wrong_all"], r["mixed"], r["wrong_all_same_category"]]
            for s in MAIN_SCOPES
            for r in [data["stability"][s]]
        ],
    )
    for scope in MAIN_SCOPES:
        r = data["stability"][scope]
        lines += [f"### {SCOPES[scope]}", ""]
        lines += table(
            ["Aciertos de siete en turnos mixtos", "Turnos"], [[k, v] for k, v in r["mixed_correct_count"].items()]
        )
        lines += table(
            ["Categoría del error persistente", *SEVEN],
            [[c, *[r["wrong_all_by_run_category"][v].get(c, 0) for v in SEVEN]] for c in ORDEN],
        )
    lines += ["## Techos con gold e intervalos pareados frente a base", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", ""]
        lines += table(
            [
                "Conjunto",
                "EX %",
                "Errores base recuperados",
                "% de errores base",
                "Errores restantes",
                "ΔEX pp",
                "IC inferior",
                "IC superior",
                "Diálogos",
            ],
            [
                [
                    name,
                    r["ex_pct"],
                    r["repaired"],
                    r["repaired_error_pct"],
                    r["residual_errors"],
                    r["delta_vs_base"]["diff_pp"],
                    r["delta_vs_base"]["low_pp"],
                    r["delta_vs_base"]["high_pp"],
                    r["delta_vs_base"]["n_dialogues"],
                ]
                for name, item in data["ceilings"].items()
                for r in [item["scopes"][scope]]
            ],
        )
    lines += [
        "## Cambios de SQL sin gold",
        "",
        "Los recuentos pueden solaparse. La clasificación de cambios no consulta gold; la separación entre ganancias y pérdidas sí depende del EX almacenado.",
        "",
    ]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", ""]
        for event in ("wins", "losses"):
            lines += ["Ganancias:" if event == "wins" else "Pérdidas:", ""]
            lines += table(
                ["Cambio", *VARIANTS],
                [
                    [label, *[data["mechanisms"][v][scope][event]["counts"][tag] for v in VARIANTS]]
                    for tag, label in MECHANISMS.items()
                ]
                + [
                    ["Total turnos", *[data["mechanisms"][v][scope][event]["turns"] for v in VARIANTS]],
                    [
                        "No analizable o no Query (incluido en otros)",
                        *[data["mechanisms"][v][scope][event]["unparseable_or_not_query"] for v in VARIANTS],
                    ],
                ],
            )
    lines += [
        "## Suelo de ruido",
        "",
        "null: no se proporcionaron repeticiones de base."
        if data["noise_floor"] is None
        else "Las repeticiones se incluyen en las mismas tablas de ganancias y pérdidas.",
        "",
        "## Validación y límites",
        "",
    ]
    lines += [f"- {key}: {fmt(value)}." for key, value in data["validation"].items() if key != "contradictions"]
    lines += [
        f"- Contradicciones con el handoff: {len(data['validation']['contradictions'])}.",
        *[f"- {x}" for x in data["limitations"]],
        "",
    ]
    return "\n".join(lines)


def report_markdown(data: dict, audit: dict) -> str:
    lines = [
        "# Informe de Codex — cierre MVP, análisis A",
        "",
        "## Ejecución",
        "",
        "Se ejecutó desde `artefacto/`:",
        "",
        "```sh",
        audit["command"],
        "```",
        "",
    ]
    lines += [
        f"Se procesaron {data['sample']['turns']} turnos y {data['sample']['dialogues']} diálogos por ejecución. Duraciones: {fmt(audit['seconds'][0])} s y {fmt(audit['seconds'][1])} s; límite por ejecución: {audit['limit_seconds']} s.",
        "",
        "Artefactos: [script](../../resultados/exploracion/cierre_mvp/codex/mapa.py), [JSON](../../resultados/exploracion/cierre_mvp/codex/mapa.json), [tablas](../../resultados/exploracion/cierre_mvp/codex/mapa.md) y [verificación](../../resultados/exploracion/cierre_mvp/codex/verificacion_A.json).",
        "",
    ]
    lines += criteria_markdown(data)
    lines += ["## Resultados principales", ""]
    lines += table(
        ["Variante", "Ganancias t ≥ 2", "Pérdidas t ≥ 2", "ΔEX pp"],
        [
            [v, r["wins"], r["losses"], r["net_pp"]]
            for v in VARIANTS
            for r in [data["comparisons"][v]["scopes"]["t_ge_2"]]
        ],
    )
    lines += table(
        ["Techo", "EX t ≥ 2 %", "ΔEX pp", "IC inferior", "IC superior"],
        [
            [v, r["ex_pct"], r["delta_vs_base"]["diff_pp"], r["delta_vs_base"]["low_pp"], r["delta_vs_base"]["high_pp"]]
            for v in ("all_seven", "all_eight_with_ag")
            for r in [data["ceilings"][v]["scopes"]["t_ge_2"]]
        ],
    )
    lines += ["## Controles y alcance", ""]
    lines += [
        f"- Ruff check: {fmt(audit['ruff_check'])}; Ruff format: {fmt(audit['ruff_format'])}.",
        f"- JSON idéntico byte a byte en ejecuciones independientes: {fmt(audit['json_identical'])}; Markdown idéntico: {fmt(audit['markdown_identical'])}.",
        f"- SHA-256 de mapa.json: `{audit['json_sha256']}`.",
        f"- Ejecuciones bajo el límite: {fmt(audit['under_limit'])}; salidas sin rutas absolutas: {fmt(audit['no_absolute_paths'])}.",
        f"- Contradicciones detectadas con el handoff: {len(data['validation']['contradictions'])}. Se comprobaron claves, muestra, modelo, raíz por metadatos, preguntas, gold y bases; no se imputaron campos obligatorios.",
        "- La presencia condicional de escalated y la ausencia de state/restricted en ag corresponden al flujo implementado. Se informan correcciones intentadas y seleccionadas por separado.",
        "- La expresión «mejor variante» se operacionaliza por saldo objetivo; también se muestra la elección por EX. No se asigna a A2 un umbral ausente del handoff.",
        "- No se hicieron llamadas a modelos o API, consultas de red, reejecuciones de SQL ni gastos. No se leyó .env, SParC dev, CoSQL ni el análisis independiente de Claude.",
        "- No se modificaron fuentes, pruebas, configuraciones ni ejecuciones. No se ejecutaron B o C, no se creó una política de selección y no se decidió S5. No se hizo commit, tag ni push.",
        "- No se añadieron repeticiones; el suelo de ruido es null."
        if data["noise_floor"] is None
        else "- Se usaron únicamente las repeticiones indicadas en el comando.",
        "",
        "## Límites",
        "",
        *[f"- {x}" for x in data["limitations"]],
        "",
        "## Lectura de Codex",
        "",
        "Opinión: el techo con gold justifica estudiar si existe una señal utilizable para seleccionar salidas, pero no demuestra que tal señal exista.",
        "La dispersión de ganancias y pérdidas debe interpretarse junto con el historial propio de cada ejecución y la ausencia de una estimación de ruido cuando no hay repeticiones.",
        "Se considera útil comparar primero las definiciones y los recuentos con el análisis independiente antes de plantear otro ajuste.",
        "El criterio A1 y estos techos, por sí solos, no bastan para decidir la inclusión de módulos en S5; la decisión corresponde a la autora.",
        "",
    ]
    return "\n".join(lines)


def verify(repeats: list[str]) -> None:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    repeat_args = [arg for rid in repeats for arg in ("--repeat", rid)]
    command = [".venv/bin/python", str(SCRIPT), *repeat_args]
    durations, payloads = [], []
    for _ in range(2):
        start = perf_counter()
        subprocess.run(command, check=True, env=env, timeout=600)
        durations.append(round(perf_counter() - start, 6))
        payloads.append(((OUT / "mapa.json").read_bytes(), (OUT / "mapa.md").read_bytes()))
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
        "command": " ".join([".venv/bin/python", str(SCRIPT), "--verify", *repeat_args]),
        "seconds": durations,
        "limit_seconds": 600,
        "under_limit": all(t < 600 for t in durations),
        "json_identical": payloads[0][0] == payloads[1][0],
        "markdown_identical": payloads[0][1] == payloads[1][1],
        "json_sha256": hashlib.sha256(payloads[1][0]).hexdigest(),
        "script_sha256": digest(SCRIPT),
        "ruff_check": check.returncode == 0,
        "ruff_format": formatting.returncode == 0,
        "no_absolute_paths": True,
    }
    report = report_markdown(data, audit)
    for content in (*payloads[1], dump(audit).encode(), report.encode()):
        require(b"/home/" not in content and b"/tmp/" not in content, "Ruta absoluta en salida")
    (OUT / "verificacion_A.json").write_text(dump(audit), encoding="utf-8")
    REPORT.write_text(report, encoding="utf-8")
    print(dump(audit), end="")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", action="append", default=[], metavar="RUN_ID")
    parser.add_argument(
        "--verify", action="store_true", help="Ejecuta dos veces, compara bytes, comprueba ruff y genera el informe"
    )
    args = parser.parse_args()
    require(Path("src/schema_agent").is_dir(), "Se debe ejecutar desde artefacto/")
    OUT.mkdir(parents=True, exist_ok=True)
    if args.verify:
        verify(args.repeat)
        return
    data = build(args.repeat)
    (OUT / "mapa.json").write_text(dump(data), encoding="utf-8")
    # Se vuelve a leer el JSON persistido: el Markdown no deriva de un cálculo paralelo.
    (OUT / "mapa.md").write_text(markdown(json.loads((OUT / "mapa.json").read_text())), encoding="utf-8")
    print(f"Análisis A guardado en {OUT}; repeticiones: {len(args.repeat)}")


if __name__ == "__main__":
    main()
