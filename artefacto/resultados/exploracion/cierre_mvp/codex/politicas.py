# ruff: noqa: E501  # Prosa del informe generado y definiciones completas de las reglas.
"""Análisis B offline. Desde artefacto/: .venv/bin/python resultados/exploracion/cierre_mvp/codex/politicas.py --verify."""

from __future__ import annotations

import argparse
import ast
import hashlib
import itertools
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

sys.dont_write_bytecode = True

from mapa import (  # noqa: E402
    MAIN_SCOPES,
    MECHANISMS,
    MVPS,
    OUT,
    SCOPES,
    VARIANTS,
    digest,
    dump,
    fmt,
    load_runs,
    mechanism,
    pct,
    require,
    sql_features,
    table,
)

from schema_agent.gate.stats import PairedBootstrap, Ratio  # noqa: E402
from schema_agent.llm.client import DEFAULT_DECODING  # noqa: E402

SCRIPT = OUT / "politicas.py"
REPORT = Path("specs/007-valores-ejemplos/codex_cierre_B_informe.md")
HANDOFF = Path("specs/007-valores-ejemplos/HANDOFF_codex_cierre_mvp.md")
CUE_SOURCE = Path("resultados/exploracion/diseno/diseno.py")
POWER_SOURCE = Path("resultados/ejemplos/ajuste/potencia.json")
SEED = 2026
FOLDS = 5
RESAMPLES = 10_000
# Rejillas fijadas en el código; nunca se derivan de EX ni de cuantiles de la muestra.
PRE_GRID = {
    "turn": [1, 2, 3, 4, 5],
    "question_words": [5, 10, 15, 20, 30],
    "anaphora": [0.5],
    "schema_tables": [1, 3, 5, 10, 20],
    "schema_columns": [10, 25, 50, 100, 250],
    "state_size": [0, 3, 6, 12, 24],
    "restricted": [0.5],
    "top_cosine": [0.70, 0.80, 0.85, 0.90, 0.95],
    "cosine_gap": [0.01, 0.03, 0.05, 0.10, 0.20],
}
POST_GRID = {
    **{
        f"{run}_{feature}": [0.5]
        for run in ("base", "variant")
        for feature in (
            "empty",
            "execution_error",
            "escalated",
            "correction_attempted",
            "correction_selected",
            "parse_ok",
        )
    },
    "base_sql_length": [50, 100, 150, 250, 400],
    "variant_sql_length": [50, 100, 150, 250, 400],
    **{f"change_{tag}": [0.5] for tag in MECHANISMS},
    "change_unparseable": [0.5],
}
OPERATORS = ("le", "gt")
FAMILY_ORDER = ("F1", "F2", "F3", "F4")


def mask_of(indices) -> int:
    return sum(1 << i for i in indices)


def flags_mask(values) -> int:
    return mask_of(i for i, value in enumerate(values) if value)


def indices_of(mask: int):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def read_cue() -> re.Pattern:
    # Solo se lee la asignación literal; importar diseno ejecutaría imports ajenos al análisis.
    tree = ast.parse(CUE_SOURCE.read_text())
    assignment = next(
        n
        for n in tree.body
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "CUE" for t in n.targets)
    )
    call = assignment.value
    require(isinstance(call, ast.Call) and ast.unparse(call.func) == "re.compile", "CUE ya no es re.compile")
    require(len(call.args) == 2 and ast.unparse(call.args[1]) == "re.I", "CUE usa otros argumentos")
    return re.compile(ast.literal_eval(call.args[0]), re.I)


def determinism_check(loaded: dict, records: dict, keys: list) -> dict:
    require(DEFAULT_DECODING["temperature"] == 0.0, "DEFAULT_DECODING no tiene temperatura cero")
    for v, item in loaded.items():
        require(item.run.decoding == DEFAULT_DECODING, f"Decodificación distinta: {v}")
    counts = {}
    for v in MVPS["MVP-4"]:
        eligible = []
        for k in keys:
            r = records[v][k]
            d = r.output.details["inherit"]
            require({"applied", "reused"} <= d.keys(), f"Falta applied/reused: {v}")
            if (
                d["applied"] is False
                and d["reused"] is False
                and r.input["previous_predicted_sql"] == records["base"][k].input["previous_predicted_sql"]
            ):
                eligible.append(k)
        scopes = {}
        for scope in MAIN_SCOPES:
            selected = [k for k in eligible if scope == "all" or (k[1] == 1 if scope == "t1" else k[1] >= 2)]
            matches = sum(records[v][k].output.sql == records["base"][k].output.sql for k in selected)
            scopes[scope] = {"eligible": len(selected), "same_sql": matches, "different_sql": len(selected) - matches}
        counts[v] = scopes
    differences = sum(c["all"]["different_sql"] for c in counts.values())
    result = {
        "decoding": DEFAULT_DECODING,
        "by_variant": counts,
        "eligible_comparisons": sum(c["all"]["eligible"] for c in counts.values()),
        "different_sql": differences,
        "all_match": differences == 0,
        "repeat_runs": 0,
        "repeat_vote_gain_measured": None,
        "handoff_assumption": "El handoff toma la coincidencia de estos controles como supuesto de repetición idéntica de base y, bajo ese supuesto, el voto de repeticiones no cambia la salida.",
        "scope": "Se comprueba igualdad textual del SQL final solo en los turnos elegibles. No se ejecutan repeticiones de base; el control no mide otros contextos ni garantiza el comportamiento futuro del proveedor.",
    }
    if differences:
        (OUT / "politicas_determinismo_fallo.json").write_text(dump(result))
        raise ValueError(
            "El control de determinismo encontró diferencias; se detiene B. Véase politicas_determinismo_fallo.json"
        )
    return result


@dataclass(frozen=True)
class RuntimeTurn:
    """Proyección de información disponible en ejecución: no contiene EX, QM ni gold_sql."""

    before: dict
    after: dict
    sql: str
    result_key: tuple
    row_cap: bool
    llm_calls: int


def result_key(ok: bool, rows: list, run: str) -> tuple:
    if not ok:
        return ("failed", run)  # Los fallos de distintos candidatos no forman consenso.
    # Multiconjunto de filas: se ignora su orden, se conservan duplicados y orden de columnas.
    encoded = tuple(sorted(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False) for row in rows))
    return ("success", encoded)


def project_runtime(record, run: str, cue: re.Pattern) -> RuntimeTurn:
    details = record.output.details
    schema = details["schema_size"]
    require({"tables", "columns"} <= schema.keys(), f"Falta tamaño del esquema: {run}")
    before = {
        "turn": record.turn,
        "question_words": len(record.input["question"].split()),
        "anaphora": bool(cue.search(record.input["question"])),
        "schema_tables": schema["tables"],
        "schema_columns": schema["columns"],
        "state_size": None,
        "restricted": None,
        "top_cosine": None,
        "cosine_gap": None,
    }
    if run != "ag":
        require(
            "items" in details["state"] and "full_schema" in details["restricted"], f"Falta estado/restricción: {run}"
        )
        before["state_size"] = len(details["state"]["items"])
        before["restricted"] = not details["restricted"]["full_schema"]
    if run in MVPS["MVP-5"]:
        require("retrieval" in details["fewshot"], f"Falta recuperación: {run}")
        retrieval = details["fewshot"]["retrieval"]
        require("items" in retrieval, f"Faltan ejemplos recuperados: {run}")
        require(all("cosine" in item for item in retrieval["items"]), f"Falta coseno: {run}")
        cosines = [item["cosine"] for item in retrieval["items"]]
        require(all(math.isfinite(x) for x in cosines), f"Coseno no finito: {run}")
        require(cosines == sorted(cosines, reverse=True), f"Recuperación no ordenada: {run}")
        if cosines:
            before["top_cosine"] = cosines[0]
            before["cosine_gap"] = cosines[0] - cosines[-1]
    flow = details["agentic"]
    sql = record.output.sql
    execution = record.execution
    after = {
        "empty": execution.ok and not execution.rows,
        "execution_error": not execution.ok,
        "escalated": "escalated" in flow,
        "correction_attempted": flow["correction"] is not None,
        "correction_selected": flow["reason"] == "corrected",
        "parse_ok": sql_features(sql) is not None,
        "sql_length": len(sql.strip()),
    }
    return RuntimeTurn(
        before,
        after,
        sql,
        result_key(execution.ok, execution.rows, run),
        len(execution.rows) == 100,
        len(record.output.llm_calls),
    )


def describe_feature(values: list) -> dict:
    present = [v for v in values if v is not None]
    return {
        "n": len(values),
        "missing": len(values) - len(present),
        "min": min(present) if present else None,
        "max": max(present) if present else None,
        "mean": round(statistics.mean(present), 6) if present else None,
        "median": statistics.median(present) if present else None,
    }


def extract_features(runtime: dict) -> tuple[dict, dict]:
    """No se recibe ningún registro con etiquetas de evaluación."""
    features = {}
    for v in VARIANTS:
        values = {name: [] for name in (*PRE_GRID, *POST_GRID, "results_agree", "base_empty_or_error")}
        for b, m in zip(runtime["base"], runtime[v], strict=True):
            for name in PRE_GRID:
                values[name].append(m.before[name] if name in ("top_cosine", "cosine_gap") else b.before[name])
            for prefix, item in (("base", b), ("variant", m)):
                for name, value in item.after.items():
                    values[f"{prefix}_{name}"].append(value)
            tags, failed = mechanism(b.sql, m.sql)
            for name in MECHANISMS:
                values[f"change_{name}"].append(name in tags)
            values["change_unparseable"].append(failed)
            values["results_agree"].append(b.result_key == m.result_key)
            values["base_empty_or_error"].append(b.after["empty"] or b.after["execution_error"])
        features[v] = values
    summary = {
        "per_run": {
            run: {
                "before": {name: describe_feature([r.before[name] for r in rows]) for name in PRE_GRID},
                "after": {name: describe_feature([r.after[name] for r in rows]) for name in rows[0].after},
                "row_cap_turns": sum(r.row_cap for r in rows),
            }
            for run, rows in runtime.items()
        },
        "used_by_variant": {
            v: {name: describe_feature(vals) for name, vals in fs.items()} for v, fs in features.items()
        },
    }
    return features, summary


@dataclass(frozen=True)
class Condition:
    id: str
    family: str
    variant: str
    feature: str
    operator: str
    threshold: float | None
    disagreement_required: bool
    mask: int

    def public(self) -> dict:
        return {
            "id": self.id,
            "family": self.family,
            "variant": self.variant,
            "feature": self.feature,
            "operator": self.operator,
            "threshold": self.threshold,
            "disagreement_required": self.disagreement_required,
        }


@dataclass(frozen=True)
class Policy:
    id: str
    family: str
    members: tuple[str, ...]
    conditions: tuple[str, ...]
    selections: tuple[tuple[str, int], ...]  # Solo las selecciones distintas de base.

    def public(self) -> dict:
        return {
            "id": self.id,
            "family": self.family,
            "available_outputs": ("base", *self.members) if len(self.members) == 1 else self.members,
            "generation_mode": "choose_one" if len(self.members) == 1 else "generate_all",
            "conditions": self.conditions,
            "calls_per_turn": len(self.members),
        }


def conditions_for(features: dict) -> dict:
    result = {}
    for v, values in features.items():
        first, second = [], []
        for name, thresholds in PRE_GRID.items():
            if name in ("top_cosine", "cosine_gap") and v not in MVPS["MVP-5"]:
                continue
            for threshold in thresholds:
                for op in OPERATORS:
                    mask = flags_mask(
                        x is not None and (x <= threshold if op == "le" else x > threshold) for x in values[name]
                    )
                    cid = f"F1:{v}:{name}:{op}:{threshold}"
                    first.append(Condition(cid, "F1", v, name, op, threshold, False, mask))
        for name in ("base_empty", "base_execution_error", "base_empty_or_error"):
            second.append(Condition(f"F2:{v}:{name}", "F2", v, name, "is_true", None, False, flags_mask(values[name])))
        disagree = flags_mask(not x for x in values["results_agree"])
        for name, thresholds in {**PRE_GRID, **POST_GRID}.items():
            if name in ("top_cosine", "cosine_gap") and v not in MVPS["MVP-5"]:
                continue
            for threshold in thresholds:
                for op in OPERATORS:
                    mask = (
                        flags_mask(
                            x is not None and (x <= threshold if op == "le" else x > threshold) for x in values[name]
                        )
                        & disagree
                    )
                    cid = f"F2:{v}:disagree:{name}:{op}:{threshold}"
                    second.append(Condition(cid, "F2", v, name, op, threshold, True, mask))
        result[v] = {"F1": first, "F2": second}
    return result


def gate_policy(condition: Condition) -> Policy:
    members = (condition.variant,) if condition.family == "F1" else ("base", condition.variant)
    # F1 ejecuta uno u otro miembro; la lista es simbólica y se resuelve al contabilizar las llamadas reales.
    return Policy(condition.id, condition.family, members, (condition.id,), ((condition.variant, condition.mask),))


def vote_policy(members: tuple, runtime: dict) -> Policy:
    selected = {v: 0 for v in members if v != "base"}
    for i in range(len(runtime["base"])):
        signatures = [runtime[v][i].result_key for v in members]
        counts = Counter(signatures)
        maximum = max(counts.values())
        modes = [signature for signature, n in counts.items() if n == maximum]
        choice = (
            "base"
            if len(modes) != 1
            else next(v for v, signature in zip(members, signatures, strict=True) if signature == modes[0])
        )
        if choice != "base":
            selected[choice] |= 1 << i
    return Policy("F3:" + "+".join(members), "F3", members, (), tuple(selected.items()))


def enumerate_policies(family: str, conditions: dict, runtime: dict):
    if family in ("F1", "F2"):
        for v in VARIANTS:
            for condition in conditions[v][family]:
                yield gate_policy(condition)
    elif family == "F3":
        for size in range(2, len(VARIANTS) + 1):
            for variants in itertools.combinations(VARIANTS, size):
                yield vote_policy(("base", *variants), runtime)
    else:
        for v in VARIANTS:
            atoms = conditions[v]["F1"] + conditions[v]["F2"]
            for a, b in itertools.combinations(atoms, 2):
                if a.feature == b.feature:
                    continue
                members = (v,) if a.family == b.family == "F1" else ("base", v)
                yield Policy(f"F4:{a.id}&{b.id}", "F4", members, (a.id, b.id), ((v, a.mask & b.mask),))


def split_dialogues(keys: list) -> tuple[list[dict], dict[str, int]]:
    dialogues = sorted({k[0] for k in keys})
    random.Random(SEED).shuffle(dialogues)
    folds = []
    for i in range(FOLDS):
        heldout = sorted(dialogues[i::FOLDS])
        chosen = set(heldout)
        folds.append(
            {
                "fold": i + 1,
                "test_dialogues": heldout,
                "test_mask": mask_of(j for j, k in enumerate(keys) if k[0] in chosen),
            }
        )
    masks = {
        "all": (1 << len(keys)) - 1,
        "t1": mask_of(i for i, k in enumerate(keys) if k[1] == 1),
        "t_ge_2": mask_of(i for i, k in enumerate(keys) if k[1] >= 2),
    }
    require(sum(f["test_mask"].bit_count() for f in folds) == len(keys), "Folds sin cobertura completa")
    require(all(not a["test_mask"] & b["test_mask"] for a, b in itertools.combinations(folds, 2)), "Folds solapados")
    return folds, masks


def outcome_masks(records: dict, keys: list) -> tuple[dict, dict]:
    wins, losses = {}, {}
    for v in VARIANTS:
        wins[v] = flags_mask(records["base"][k].ex == 0 and records[v][k].ex == 1 for k in keys)
        losses[v] = flags_mask(records["base"][k].ex == 1 and records[v][k].ex == 0 for k in keys)
    return wins, losses


def net_score(policy: Policy, scope: int, wins: dict, losses: dict) -> int:
    return sum(
        (selected & scope & wins[v]).bit_count() - (selected & scope & losses[v]).bit_count()
        for v, selected in policy.selections
    )


def choices_for(policy: Policy, n: int) -> list[str]:
    choices = ["base"] * n
    seen = 0
    for v, mask in policy.selections:
        require(not mask & seen, "Una política elige dos salidas para el mismo turno")
        seen |= mask
        for i in indices_of(mask):
            choices[i] = v
    return choices


def nominal_and_actual(policy: Policy, choices: list[str], runtime: dict) -> tuple[list[int], list[int]]:
    nominal = [len(policy.members)] * len(choices)
    actual = [
        runtime[choices[i]][i].llm_calls
        if len(policy.members) == 1
        else sum(runtime[v][i].llm_calls for v in policy.members)
        for i in range(len(choices))
    ]
    return nominal, actual


def metrics(
    choices: list[str],
    keys: list,
    records: dict,
    scopes: dict,
    nominal: list[int],
    actual: list[int],
    bootstrap: PairedBootstrap | None = None,
) -> dict:
    result = {}
    for scope in MAIN_SCOPES:
        selected = list(indices_of(scopes[scope]))
        base_hits = sum(records["base"][keys[i]].ex for i in selected)
        hits = sum(records[choices[i]][keys[i]].ex for i in selected)
        wins = sum(records["base"][keys[i]].ex == 0 and records[choices[i]][keys[i]].ex == 1 for i in selected)
        losses = sum(records["base"][keys[i]].ex == 1 and records[choices[i]][keys[i]].ex == 0 for i in selected)
        n = len(selected)
        require(hits - base_hits == wins - losses, "Diferencia EX inconsistente")
        r = {
            "turns": n,
            "baseline_correct": base_hits,
            "correct": hits,
            "baseline_ex_pct": pct(base_hits, n),
            "ex_pct": pct(hits, n),
            "wins": wins,
            "losses": losses,
            "net": wins - losses,
            "delta_pp": pct(wins - losses, n),
            "calls_per_turn": round(sum(nominal[i] for i in selected) / n, 6),
            "stored_llm_calls_per_turn": round(sum(actual[i] for i in selected) / n, 6),
            "selected_run_counts": dict(sorted(Counter(choices[i] for i in selected).items())),
        }
        if bootstrap:
            groups = {}
            for i in selected:
                groups.setdefault(keys[i][0], []).append(i)
            pairs = [
                (
                    Ratio(sum(records["base"][keys[i]].ex for i in groups[d]), len(groups[d])),
                    Ratio(sum(records[choices[i]][keys[i]].ex for i in groups[d]), len(groups[d])),
                )
                for d in sorted(groups)
            ]
            interval = bootstrap.interval(pairs)
            r["delta_ci"] = interval.to_dict()
            r["ci_lower_positive"] = interval.low_pp > 0
        result[scope] = r
    return result


def evaluate_family(
    family: str,
    conditions: dict,
    runtime: dict,
    records: dict,
    keys: list,
    folds: list,
    scopes: dict,
    bootstrap: PairedBootstrap,
) -> tuple[dict, dict]:
    wins, losses = outcome_masks(records, keys)
    # Slot inicial: muestra completa. Los siguientes slots excluyen el fold correspondiente.
    masks = [scopes["t_ge_2"], *[scopes["t_ge_2"] & ~f["test_mask"] for f in folds]]
    best: list[Policy | None] = [None] * len(masks)
    best_score: list[int | None] = [None] * len(masks)
    tie_counts = [0] * len(masks)
    count = 0
    by_variant = Counter()
    by_calls = Counter()
    one_call_count = 0
    catalog_votes = []
    for policy in enumerate_policies(family, conditions, runtime):
        count += 1
        by_calls[str(len(policy.members))] += 1
        if family == "F3":
            catalog_votes.append(policy.public())
        else:
            by_variant[policy.selections[0][0]] += 1
        if len(policy.members) == 1:
            one_call_count += 1
        for j, mask in enumerate(masks):
            score = net_score(policy, mask, wins, losses)
            if best[j] is None or score > best_score[j]:
                best[j], best_score[j], tie_counts[j] = policy, score, 1
            elif score == best_score[j]:
                tie_counts[j] += 1
    require(all(p is not None for p in best), f"Familia sin candidatos: {family}")
    selected_all = best[0]
    all_choices = choices_for(selected_all, len(keys))
    nominal, actual = nominal_and_actual(selected_all, all_choices, runtime)
    in_sample = metrics(all_choices, keys, records, scopes, nominal, actual)
    heldout_choices = [None] * len(keys)
    heldout_nominal, heldout_actual = [0] * len(keys), [0] * len(keys)
    fold_results = []
    for j, fold in enumerate(folds, start=1):
        policy = best[j]
        choices = choices_for(policy, len(keys))
        nominal, actual = nominal_and_actual(policy, choices, runtime)
        for i in indices_of(fold["test_mask"]):
            require(heldout_choices[i] is None, "Turno de prueba puntuado dos veces")
            heldout_choices[i], heldout_nominal[i], heldout_actual[i] = choices[i], nominal[i], actual[i]
        train_indices = list(indices_of(masks[j]))
        direct_train_net = sum(records[choices[i]][keys[i]].ex - records["base"][keys[i]].ex for i in train_indices)
        require(
            direct_train_net == best_score[j], "La selección no coincide con la puntuación directa del entrenamiento"
        )
        test_metrics = metrics(
            choices, keys, records, {s: mask & fold["test_mask"] for s, mask in scopes.items()}, nominal, actual
        )
        fold_results.append(
            {
                "fold": fold["fold"],
                "policy": policy.public(),
                "train_turns_t_ge_2": len(train_indices),
                "train_net": direct_train_net,
                "train_delta_pp": pct(direct_train_net, len(train_indices)),
                "tied_best_candidates": tie_counts[j],
                "heldout": test_metrics,
            }
        )
    require(all(v is not None for v in heldout_choices), "Turno sin predicción fuera de muestra")
    pooled = metrics(heldout_choices, keys, records, scopes, heldout_nominal, heldout_actual, bootstrap)
    frequency = Counter(p.id for p in best[1:])
    criterion = (
        100 * pooled["t_ge_2"]["net"] / pooled["t_ge_2"]["turns"] >= 2.0 and pooled["t_ge_2"]["ci_lower_positive"]
    )
    row = {
        "candidate_count": count,
        "candidates_by_variant": dict(by_variant),
        "candidates_by_calls_per_turn": dict(by_calls),
        "one_call_candidates": one_call_count,
        "overall_best": {"policy": selected_all.public(), "tied_best_candidates": tie_counts[0], "metrics": in_sample},
        "heldout": pooled,
        "optimism_gap_pp": {s: round(in_sample[s]["delta_pp"] - pooled[s]["delta_pp"], 6) for s in MAIN_SCOPES},
        "folds": fold_results,
        "selection_frequency": dict(sorted(frequency.items())),
        "distinct_selected_policies": len(frequency),
        "most_frequent_policy_folds": max(frequency.values()),
        "same_policy_all_folds": len(frequency) == 1,
        "B1": criterion,
    }
    if family == "F3":
        require(
            count == sum(math.comb(len(VARIANTS), n) for n in range(2, len(VARIANTS) + 1)), "Faltan subconjuntos F3"
        )
    # Se conserva una huella de las decisiones fuera de muestra, sin publicar filas de preguntas/SQL.
    row["heldout_choices_sha256"] = hashlib.sha256(
        dump([[*k, v] for k, v in zip(keys, heldout_choices, strict=True)]).encode()
    ).hexdigest()
    return row, {"votes": catalog_votes}


def feature_audit(runtime: dict, features: dict, conditions: dict, keys: list) -> dict:
    require(
        set(RuntimeTurn.__dataclass_fields__) == {"before", "after", "sql", "result_key", "row_cap", "llm_calls"},
        "Campos no autorizados en la proyección de ejecución",
    )
    for v in VARIANTS:
        require(all(len(values) == len(keys) for values in features[v].values()), f"Vector incompleto: {v}")
        for name in PRE_GRID:
            if name not in ("top_cosine", "cosine_gap"):
                require(
                    features[v][name] == [r.before[name] for r in runtime["base"]],
                    "F1 usa información posterior o de otra historia para una variable compartida",
                )
        for condition in conditions[v]["F1"]:
            require(
                condition.feature in PRE_GRID and not condition.disagreement_required,
                "Fuga de información posterior en F1",
            )
    require(all(len(grid) <= 5 for grid in (*PRE_GRID.values(), *POST_GRID.values())), "Demasiados umbrales")
    return {
        "runtime_projection_excludes_gold_ex_qm": True,
        "pre_generation_uses_baseline_snapshot": True,
        "shared_pre_features_identical_across_variants": True,
        "fixed_grids_at_most_five_thresholds": True,
        "feature_vectors_complete": True,
    }


def build() -> dict:
    ids, loaded, records, keys, hashes = load_runs([])
    control = determinism_check(loaded, records, keys)
    cue = read_cue()
    runtime = {run: [project_runtime(records[run][k], run, cue) for k in keys] for run in ids}
    require(sum(r.row_cap for r in runtime["base"]) == 35, "El número de turnos base con 100 filas difiere del handoff")
    features, feature_summary = extract_features(runtime)
    conditions = conditions_for(features)
    checks = feature_audit(runtime, features, conditions, keys)
    folds, scopes = split_dialogues(keys)
    bootstrap = PairedBootstrap(resamples=RESAMPLES, seed=SEED)
    families, vote_catalog = {}, []
    for family in FAMILY_ORDER:
        families[family], extra = evaluate_family(family, conditions, runtime, records, keys, folds, scopes, bootstrap)
        if family == "F3":
            vote_catalog = extra["votes"]
    source_power = json.loads(POWER_SOURCE.read_text())
    power = {name: source_power[name] for name in ("capacity", "mdd_at_recommended_pp", "recommended_n", "target_pp")}
    require(power["capacity"] == 1018, "Capacidad de compuerta distinta del handoff")
    references = {}
    for run in ids:
        references[run] = metrics(
            [run] * len(keys), keys, records, scopes, [1] * len(keys), [r.llm_calls for r in runtime[run]]
        )
    definitions = {
        "features_before": "turn y longitud por separación de espacios de la pregunta; CUE original sin cambios; tablas, columnas, número de items del estado y restricted desde la instantánea de base anterior a generar el SQL del turno. Solo top_cosine y cosine_gap proceden de la recuperación de la variante, disponible antes de su generación.",
        "features_after": "Vacío: ejecución correcta sin filas. Error: execution.ok falso. Escalado: presencia de agentic.escalated. Se distinguen correction no nulo y reason=corrected. Parse status del SQL final: sqlglot reconoce una Query mediante sql_features de A. Longitud SQL: caracteres sin espacios exteriores. Cambios estructurales: mechanism de A, solo con SQL predichos.",
        "missing": "Estado/restricción de ag y cosenos de configuraciones sin recuperación son null. Una recuperación vacía produce cosenos null; toda comparación de umbral con null devuelve falso. No se imputan valores ni se usa gold.",
        "result_equality": "Igualdad de multiconjuntos de filas exitosas mediante JSON de cada fila ordenado: se ignora el orden de las filas, se conservan duplicados, orden de columnas y representación de tipos numéricos. No se usa gold para decidir orden ni equivalencia. Los fallos de distintos candidatos no coinciden. Resultados vacíos exitosos sí coinciden; sin metadatos de columnas no se distingue su aridad.",
        "row_cap": "Las filas almacenadas se limitan a 100 por turno. La igualdad o desigualdad de resultados es aproximada cuando alguno alcanza ese límite; no se reejecuta SQL ni se completan resultados.",
        "F1": "Se elige la variante cuando una variable previa cumple <= umbral o > umbral; si no, base. Se genera una sola configuración. No se examinan sus SQL, ejecuciones o escalados para decidir.",
        "F2": "Se generan base y variante; se elige variante si base está vacía, falla, o está vacía/falla; además se enumeran reglas de desacuerdo de resultados AND una comparación de variable previa o posterior. Si la condición es falsa, se conserva base.",
        "F3": "Se genera cada miembro del subconjunto, se elige la clase modal de resultados por pluralidad y se devuelve base ante cualquier empate de clases, aunque base no pertenezca a las clases empatadas. En una clase ganadora se elige el primer miembro en el orden base,r1,r2,r3,ej1,ej2,ej3. Los fallos no forman consenso entre candidatos.",
        "F4": "Conjunción de dos condiciones del catálogo F1+F2 de la misma variante, con nombres de variable distintos. Se mantienen condiciones redundantes o sin activación y no se deduplican según EX ni según los datos. Dos condiciones F1 requieren una configuración; si alguna es F2 se generan ambas, sin atajos de coste.",
        "enumeration": "Orden de variantes r1,r2,r3,ej1,ej2,ej3. F1/F2: orden de variables y rejillas publicado, umbral ascendente, <= antes de >. F2 empieza por empty, error, empty_or_error. F3: tamaño creciente y combinaciones en orden de variantes. F4: pares i<j del catálogo F1 seguido de F2 para cada variante, excluyendo la misma variable. Empates de puntuación: primer candidato enumerado; sin reajustar umbrales.",
        "selection": "Se maximiza la diferencia de aciertos EX en t≥2 de los otros folds; su denominador es común a los candidatos. Se aplica la misma política elegida a turno 1 y todos los turnos de prueba. La puntuación agrupada contiene una única selección fuera de muestra para cada turno.",
        "calls": "calls_per_turn cuenta configuraciones candidatas generadas: una en F1, dos en F2, tamaño del subconjunto en F3; en F4 depende de las condiciones. stored_llm_calls_per_turn suma las llamadas registradas de las configuraciones generadas, incluidas decisiones del módulo, escalados y correcciones. Son costes contrafactuales sobre registros existentes, no llamadas hechas por este análisis.",
        "bootstrap": "PairedBootstrap importado; proporciones agregadas de turnos, remuestreo pareado por diálogo, con las decisiones fuera de muestra ya fijadas. Se publican intervalos percentiles y no se vuelve a seleccionar políticas dentro de cada remuestra.",
        "criteria": "B1 por familia: ΔEX fuera de muestra en t≥2 ≥2 pp y límite inferior del IC >0. B2 aplica el mismo criterio solo a F1, como exige el handoff; no se redefine usando el subconjunto de F4 con una llamada.",
    }
    limitations = [
        "Se mezclan turnos de ejecuciones con historiales predichos propios. No se regenera el historial que produciría una política combinada; la validación es offline y no demuestra el efecto en una ejecución nueva de esa política.",
        f"La compuerta de {power['capacity']} diálogos detecta aproximadamente {power['mdd_at_recommended_pp']} pp según {POWER_SOURCE}; ese valor procede del ajuste de ej3 y no es una potencia recalculada para estas políticas.",
        definitions["row_cap"],
        definitions["result_equality"],
        "Los folds separan diálogos, no bases de datos; este resultado no mide generalización a bases inéditas. La muestra de ajuste ya se utilizó para diseñar los módulos.",
        "Los intervalos remuestrean las predicciones fuera de muestra fijadas; no incorporan la variación de volver a elegir políticas ni corrigen comparaciones entre familias. El máximo dentro de muestra se informa para exponer el optimismo de la búsqueda.",
        control["scope"],
        definitions["calls"],
    ]
    return {
        "analysis": "B",
        "exploratory": True,
        "runs": ids,
        "input_hashes": hashes,
        "source_hashes": {
            str(path): digest(path)
            for path in (HANDOFF, CUE_SOURCE, POWER_SOURCE, OUT / "mapa.py", Path("src/schema_agent/llm/client.py"))
        },
        "sample": {
            "dialogues": len({k[0] for k in keys}),
            "turns": len(keys),
            "scopes": {s: scopes[s].bit_count() for s in MAIN_SCOPES},
            "split": "train",
        },
        "determinism": control,
        "definitions": definitions,
        "features": {
            "cue_pattern": cue.pattern,
            "cue_flags": "IGNORECASE",
            "pre_grid": PRE_GRID,
            "pre_feature_order": list(PRE_GRID),
            "post_grid": POST_GRID,
            "post_feature_order": list(POST_GRID),
            "operators": OPERATORS,
            "summaries": feature_summary,
        },
        "catalog": {
            "variant_order": VARIANTS,
            "atomic_conditions": {
                v: {f: [c.public() for c in conditions[v][f]] for f in ("F1", "F2")} for v in VARIANTS
            },
            "F3_subsets": vote_catalog,
            "F4_enumeration": definitions["F4"] + " " + definitions["enumeration"],
            "family_counts": {f: families[f]["candidate_count"] for f in FAMILY_ORDER},
        },
        "validation": {
            "seed": SEED,
            "fold_count": FOLDS,
            "fold_assignment": "random.Random(seed).shuffle(sorted(dialogue_indices)); fold i = shuffled[i::fold_count]",
            "bootstrap_resamples": RESAMPLES,
            "bootstrap_level": 0.95,
            "folds": [
                {
                    "fold": f["fold"],
                    "test_dialogues": f["test_dialogues"],
                    "test_turns": f["test_mask"].bit_count(),
                    "test_turns_t_ge_2": (f["test_mask"] & scopes["t_ge_2"]).bit_count(),
                }
                for f in folds
            ],
            "checks": {
                **checks,
                "same_780_keys": True,
                "disjoint_dialogue_folds": True,
                "each_turn_scored_once_out_of_fold": True,
                "training_scores_match_direct_count": True,
            },
            "contradictions": [],
        },
        "families": families,
        "references": references,
        "power_reference": power,
        "criteria": {"B1": {f: families[f]["B1"] for f in FAMILY_ORDER}, "B2": families["F1"]["B1"]},
        "limitations": limitations,
    }


def family_table(data: dict, scope: str) -> list[str]:
    rows = []
    for family in FAMILY_ORDER:
        f = data["families"][family]
        m = f["heldout"][scope]
        ci = m["delta_ci"]
        rows.append(
            [
                family,
                f["candidate_count"],
                m["wins"],
                m["losses"],
                m["ex_pct"],
                m["delta_pp"],
                ci["low_pp"],
                ci["high_pp"],
                f["overall_best"]["metrics"][scope]["delta_pp"],
                f["optimism_gap_pp"][scope],
                m["calls_per_turn"],
                m["stored_llm_calls_per_turn"],
            ]
        )
    return table(
        [
            "Familia",
            "Candidatos",
            "Ganancias",
            "Pérdidas",
            "EX fuera %",
            "ΔEX fuera pp",
            "IC inferior",
            "IC superior",
            "ΔEX dentro pp",
            "Brecha pp",
            "Configuraciones / turno",
            "Llamadas LLM registradas / turno",
        ],
        rows,
    )


def criteria_markdown(data: dict) -> list[str]:
    lines = ["## Criterios preestablecidos", "", data["definitions"]["criteria"], ""]
    lines += table(
        ["Familia", "ΔEX t ≥ 2 pp", "IC inferior", "IC superior", "B1"],
        [
            [f, m["delta_pp"], m["delta_ci"]["low_pp"], m["delta_ci"]["high_pp"], data["criteria"]["B1"][f]]
            for f in FAMILY_ORDER
            for m in [data["families"][f]["heldout"]["t_ge_2"]]
        ],
    )
    lines += [f"B2 (F1): **{fmt(data['criteria']['B2'])}**.", ""]
    return lines


def determinism_markdown(data: dict) -> list[str]:
    d = data["determinism"]
    lines = [
        "## Control de determinismo",
        "",
        f"Temperatura registrada: {fmt(d['decoding']['temperature'])}. Comparaciones elegibles: {d['eligible_comparisons']}; diferencias: {d['different_sql']}; control satisfecho: {fmt(d['all_match'])}.",
        "",
    ]
    lines += table(
        ["Variante", "Estrato", "Elegibles", "SQL idéntico", "SQL diferente"],
        [
            [v, SCOPES[s], r[s]["eligible"], r[s]["same_sql"], r[s]["different_sql"]]
            for v, r in d["by_variant"].items()
            for s in MAIN_SCOPES
        ],
    )
    lines += [d["handoff_assumption"], "", d["scope"], ""]
    return lines


def markdown(data: dict) -> str:
    v = data["validation"]
    lines = [
        "# Análisis B: políticas sin gold y validación por diálogo",
        "",
        "Se evalúa la selección de salidas existentes. El gold solo interviene a través del EX almacenado al elegir políticas con los folds de entrenamiento y al medir sus resultados; ninguna regla recibe EX, QM ni gold_sql.",
        "",
        f"Muestra: {data['sample']['dialogues']} diálogos y {data['sample']['turns']} turnos de SParC train. Se utilizan {v['fold_count']} folds, semilla {v['seed']}, y {v['bootstrap_resamples']} remuestras pareadas por diálogo para intervalos de nivel {v['bootstrap_level']}.",
        "",
    ]
    lines += table(["Run", "Identificador"], [[run, rid] for run, rid in data["runs"].items()])
    lines += determinism_markdown(data)
    lines += criteria_markdown(data)
    lines += [
        "## Resultados agrupados fuera de muestra",
        "",
        "Dentro de muestra corresponde a la mejor política elegida y puntuada sobre toda la muestra. La brecha es ΔEX dentro menos ΔEX fuera. La política de cada fold se elige solo con t ≥ 2 de los otros folds.",
        "",
    ]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", "", *family_table(data, scope)]
    lines += ["## Catálogo y orden de enumeración", "", data["definitions"]["enumeration"], ""]
    lines += table(
        ["Familia", "Candidatos", "Con una configuración", "Distribución por número de configuraciones"],
        [
            [
                f,
                r["candidate_count"],
                r["one_call_candidates"],
                "; ".join(f"{k}: {n}" for k, n in r["candidates_by_calls_per_turn"].items()),
            ]
            for f, r in data["families"].items()
        ],
    )
    for family in FAMILY_ORDER:
        lines += [f"### {family}", "", data["definitions"][family], ""]
    lines += [
        "El JSON enumera todas las condiciones atómicas con identificador, variable, comparación, umbral y requisito de desacuerdo. F4 se reconstruye con todos los pares i<j de esos catálogos según la definición publicada; no se descartan condiciones por su desempeño.",
        "",
        "### Rejillas previas",
        "",
    ]
    lines += table(
        ["Variable (orden de enumeración)", "Umbrales", "Operadores"],
        [
            [name, ", ".join(map(str, data["features"]["pre_grid"][name])), "<=, >"]
            for name in data["features"]["pre_feature_order"]
        ],
    )
    lines += ["### Rejillas posteriores", ""]
    lines += table(
        ["Variable (orden de enumeración)", "Umbrales", "Operadores"],
        [
            [name, ", ".join(map(str, data["features"]["post_grid"][name])), "<=, >"]
            for name in data["features"]["post_feature_order"]
        ],
    )
    lines += ["### Subconjuntos de voto", ""]
    lines += table(
        ["Política", "Miembros", "Configuraciones / turno"],
        [[p["id"], ", ".join(p["available_outputs"]), p["calls_per_turn"]] for p in data["catalog"]["F3_subsets"]],
    )
    lines += ["## Particiones y estabilidad de la elección", "", data["validation"]["fold_assignment"], ""]
    lines += table(
        ["Fold", "Diálogos de prueba", "Turnos de prueba", "Turnos t ≥ 2"],
        [[f["fold"], len(f["test_dialogues"]), f["test_turns"], f["test_turns_t_ge_2"]] for f in v["folds"]],
    )
    lines += table(
        ["Familia", "Políticas distintas", "Máxima frecuencia en folds", "Misma política en todos"],
        [
            [f, r["distinct_selected_policies"], r["most_frequent_policy_folds"], r["same_policy_all_folds"]]
            for f, r in data["families"].items()
        ],
    )
    for family in FAMILY_ORDER:
        r = data["families"][family]
        lines += [
            f"### {family}",
            "",
            f"Mejor política en toda la muestra: `{r['overall_best']['policy']['id']}`; candidatos empatados en el máximo: {r['overall_best']['tied_best_candidates']}.",
            "",
        ]
        lines += table(
            ["Política elegida", "Folds"], [[policy, count] for policy, count in r["selection_frequency"].items()]
        )
        lines += table(
            [
                "Fold",
                "Política",
                "ΔEX entrenamiento pp",
                "Empatadas",
                "Ganancias prueba t ≥ 2",
                "Pérdidas prueba t ≥ 2",
                "ΔEX prueba pp",
                "Configuraciones / turno",
            ],
            [
                [
                    f["fold"],
                    f["policy"]["id"],
                    f["train_delta_pp"],
                    f["tied_best_candidates"],
                    f["heldout"]["t_ge_2"]["wins"],
                    f["heldout"]["t_ge_2"]["losses"],
                    f["heldout"]["t_ge_2"]["delta_pp"],
                    f["policy"]["calls_per_turn"],
                ]
                for f in r["folds"]
            ],
        )
    lines += ["## Variables y equivalencia de resultados", ""]
    for name in (
        "features_before",
        "features_after",
        "missing",
        "result_equality",
        "row_cap",
        "calls",
        "selection",
        "bootstrap",
    ):
        lines += [f"- **{name}**: {data['definitions'][name]}"]
    lines += [
        "",
        "Patrón CUE extraído de la asignación original sin importar ni ejecutar el análisis de diseño:",
        "",
        "```text",
        data["features"]["cue_pattern"],
        "```",
        "",
    ]
    lines += table(
        ["Run", "Turnos que alcanzan el límite de filas"],
        [[run, r["row_cap_turns"]] for run, r in data["features"]["summaries"]["per_run"].items()],
    )
    for run, groups in data["features"]["summaries"]["per_run"].items():
        lines += [f"### Resumen de variables: {run}", ""]
        lines += table(
            ["Momento", "Variable", "n", "Ausentes", "Mínimo", "Mediana", "Máximo", "Media"],
            [
                [when, name, r["n"], r["missing"], r["min"], r["median"], r["max"], r["mean"]]
                for when in ("before", "after")
                for name, r in groups[when].items()
            ],
        )
    lines += ["## Referencias EX de las ejecuciones originales", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", ""]
        lines += table(
            ["Run", "n", "Aciertos", "EX %", "Ganancias frente a base", "Pérdidas frente a base", "ΔEX pp"],
            [
                [
                    run,
                    r[scope]["turns"],
                    r[scope]["correct"],
                    r[scope]["ex_pct"],
                    r[scope]["wins"],
                    r[scope]["losses"],
                    r[scope]["delta_pp"],
                ]
                for run, r in data["references"].items()
            ],
        )
    lines += [
        "## Comprobaciones",
        "",
        *[f"- {k}: {fmt(value)}." for k, value in v["checks"].items()],
        f"- Contradicciones con los datos del handoff: {len(v['contradictions'])}.",
        "",
        "## Límites",
        "",
        *[f"- {limit}" for limit in data["limitations"]],
        "",
    ]
    return "\n".join(lines)


def report_markdown(data: dict, audit: dict) -> str:
    lines = [
        "# Informe de Codex — cierre MVP, análisis B",
        "",
        "## Ejecución",
        "",
        "Desde `artefacto/`:",
        "",
        "```sh",
        audit["command"],
        "```",
        "",
        f"Se analizaron {len(data['runs'])} ejecuciones con {data['sample']['turns']} turnos de {data['sample']['dialogues']} diálogos cada una. Duraciones de las ejecuciones verificadas: {fmt(audit['seconds'][0])} s y {fmt(audit['seconds'][1])} s; límite por ejecución: {audit['limit_seconds']} s.",
        "",
        "Artefactos: [script](../../resultados/exploracion/cierre_mvp/codex/politicas.py), [JSON](../../resultados/exploracion/cierre_mvp/codex/politicas.json), [tablas](../../resultados/exploracion/cierre_mvp/codex/politicas.md) y [verificación](../../resultados/exploracion/cierre_mvp/codex/verificacion_B.json).",
        "",
    ]
    lines += criteria_markdown(data)
    lines += ["## Resultados fuera de muestra", ""]
    for scope in MAIN_SCOPES:
        lines += [f"### {SCOPES[scope]}", "", *family_table(data, scope)]
    lines += determinism_markdown(data)
    lines += [
        "## Controles y decisiones de implementación",
        "",
        f"- Ruff check: {fmt(audit['ruff_check'])}; Ruff format: {fmt(audit['ruff_format'])}.",
        f"- JSON idéntico byte a byte: {fmt(audit['json_identical'])}; Markdown idéntico: {fmt(audit['markdown_identical'])}; ejecuciones bajo el límite: {fmt(audit['under_limit'])}.",
        f"- SHA-256 de politicas.json: `{audit['json_sha256']}`.",
        f"- Comprobaciones de voto, empate y equivalencia de filas: {fmt(audit['behavior_checks'])}.",
        f"- Contradicciones con los datos del handoff: {len(data['validation']['contradictions'])}. Se validaron las claves y campos requeridos; se documentaron como no aplicables los cosenos sin recuperación y el estado de ag.",
        "- Se reutilizó el cargador del análisis A y, a través de él, _inherit_pair_data; también sus diferencias estructurales. El bootstrap se importó del código del repositorio. No se modificó el análisis A.",
        "- El CUE se extrajo por AST de la asignación original; no se ejecutó diseno.py ni se leyeron sus datos CoSQL.",
        "- Se fijaron las rejillas y el orden de candidatos en el script. Los empates se resolvieron por el primer candidato. F4 combina condiciones de variables distintas para una misma variante.",
        "- Los folds son por diálogo, con cobertura única de cada turno. Las reglas reciben una proyección sin gold, EX ni QM; EX se usa exclusivamente para selección en entrenamiento y medición.",
        "- calls_per_turn cuenta configuraciones generadas; se informa aparte el número de llamadas al modelo que consta en esas ejecuciones, incluidas correcciones y decisiones del módulo.",
        "",
        "## Límites",
        "",
        *[f"- {limit}" for limit in data["limitations"]],
        "",
        "## Qué no se hizo",
        "",
        "No se hicieron llamadas a modelos ni API, gastos, consultas de red, nuevas ejecuciones del arnés o de SQL. No se leyó .env, SParC dev, CoSQL ni el análisis independiente de Claude. No se ejecutaron repeticiones ni el análisis C. No se alteraron fuentes, pruebas, configuraciones, registros o el handoff; no se hizo commit, tag ni push. No se seleccionó una configuración S5 ni se tomó una decisión por la autora.",
        "",
        "## Lectura de Codex",
        "",
        "Opinión: el catálogo evaluado no aporta evidencia suficiente para recomendar una política para S5 con el criterio fijado.",
        "La mejora del voto dentro de muestra se reduce al validar por diálogo; ese máximo no se considera una ganancia confirmada.",
        "Se considera necesario comparar los catálogos, la igualdad de resultados y las particiones con el análisis independiente, porque esas elecciones pueden explicar diferencias de cifras.",
        "La decisión sobre S5 corresponde a la autora.",
        "",
    ]
    return "\n".join(lines)


def behavior_checks() -> bool:
    require(
        result_key(True, [[1], [2], [1]], "base") == result_key(True, [[1], [1], [2]], "r1"),
        "La equivalencia depende del orden de filas",
    )
    require(result_key(True, [[1], [1]], "base") != result_key(True, [[1]], "r1"), "Se perdieron duplicados")
    require(result_key(True, [[1, 2]], "base") != result_key(True, [[2, 1]], "r1"), "Se perdió el orden de columnas")
    require(result_key(False, [], "base") != result_key(False, [], "r1"), "Los fallos forman consenso")

    def mock_rows(values: dict) -> dict:
        return {v: [RuntimeTurn({}, {}, "", result_key(True, [[value]], v), False, 1)] for v, value in values.items()}

    vote = vote_policy(("base", "r1", "r2"), mock_rows({"base": 0, "r1": 1, "r2": 1}))
    require(choices_for(vote, 1) == ["r1"], "No se eligió el primer miembro de la clase modal")
    tie = vote_policy(("base", "r1", "r2", "r3", "ej1"), mock_rows({"base": 0, "r1": 1, "r2": 1, "r3": 2, "ej1": 2}))
    require(choices_for(tie, 1) == ["base"], "El empate sin base entre las modas no devolvió base")
    return True


def verify() -> None:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    command = [".venv/bin/python", str(SCRIPT)]
    durations, payloads = [], []
    for _ in range(2):
        start = perf_counter()
        subprocess.run(command, check=True, env=env, timeout=600)
        durations.append(round(perf_counter() - start, 6))
        payloads.append(((OUT / "politicas.json").read_bytes(), (OUT / "politicas.md").read_bytes()))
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
        "under_limit": all(t < 600 for t in durations),
        "json_identical": payloads[0][0] == payloads[1][0],
        "markdown_identical": payloads[0][1] == payloads[1][1],
        "json_sha256": hashlib.sha256(payloads[1][0]).hexdigest(),
        "script_sha256": digest(SCRIPT),
        "ruff_check": check.returncode == 0,
        "ruff_format": formatting.returncode == 0,
        "behavior_checks": behavior_checks(),
        "no_absolute_paths": True,
    }
    report = report_markdown(data, audit)
    for content in (*payloads[1], dump(audit).encode(), report.encode()):
        require(b"/home/" not in content and b"/tmp/" not in content, "Ruta absoluta en salida")
    (OUT / "verificacion_B.json").write_text(dump(audit), encoding="utf-8")
    REPORT.write_text(report, encoding="utf-8")
    print(dump(audit), end="")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Dos ejecuciones independientes, Ruff e informe")
    parser.add_argument(
        "--repeat",
        action="append",
        default=[],
        metavar="RUN_ID",
        help="Reservado por compatibilidad; el handoff actualizado excluye repeticiones en B",
    )
    args = parser.parse_args()
    require(not args.repeat, "El handoff vigente sustituye las repeticiones por el control de determinismo en B")
    require(Path("src/schema_agent").is_dir(), "Se debe ejecutar desde artefacto/")
    if args.verify:
        verify()
        return
    require(behavior_checks(), "Fallaron los controles de comportamiento")
    data = build()
    (OUT / "politicas.json").write_text(dump(data), encoding="utf-8")
    (OUT / "politicas.md").write_text(markdown(json.loads((OUT / "politicas.json").read_text())), encoding="utf-8")
    print(f"Análisis B guardado en {OUT}; criterios: {json.dumps(data['criteria'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
