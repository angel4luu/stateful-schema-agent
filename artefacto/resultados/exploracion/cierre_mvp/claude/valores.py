# ruff: noqa: E501  (tablas en Markdown: una fila por línea)
"""Analysis C (Claude Code's version): value search applied offline to stored SQL (no model calls).

Two simulations per run:
- `final`: the fixer acts on the final SQL of each turn (the pre-stated criteria C1 and C2 use this one).
- `flujo`: the fixer acts where the configuration applies it, on each SQL before it is executed, following the stored
  agentic trace as far as it can be followed without the model.

Usage, from artefacto/:  python resultados/exploracion/cierre_mvp/claude/valores.py
CoSQL runs (g_ag, g_e2): aggregates only.
"""

from __future__ import annotations

import json
import re
import statistics
import time
from collections import Counter
from dataclasses import replace
from pathlib import Path

from comun import GATE, OUT, RUNS, TUNING, delta, dump, load, position
from flujo import replay

from schema_agent.data.schema import get_schema
from schema_agent.data.sparc import db_path, sha256_file
from schema_agent.fewshot.errors import value_error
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
}  # name: (run id, data root, example cases allowed)
STATUSES = ("exact", "replaced", "ambiguous", "no_match", "no_table", "unparseable")
POSITIONS = ("1", "2", "3", "≥4")


def analyse(name: str, run_id: str, root: Path, cases_allowed: bool) -> tuple[dict, list[float]]:
    meta = json.loads((RUNS / run_id / "run.json").read_text())
    sha = sha256_file(root / "tables.json")
    assert sha in str(meta["data"]), f"{name}: la raíz no coincide con la de la ejecución"
    run = load(run_id)
    keys = sorted(run)
    metrics = OfficialMetrics(root)
    fixers: dict[str, ValueFixer] = {}
    cache: dict[tuple[str, str], tuple] = {}
    times: list[float] = []

    def fix(db_id: str, sql: str):
        if (db_id, sql) not in cache:
            if db_id not in fixers:
                fixers[db_id] = ValueFixer(db_path(db_id, root), get_schema(db_id, root=root))
            cache[(db_id, sql)] = fixers[db_id].fix(sql)
        return cache[(db_id, sql)]

    def score(db_id: str, sql: str, gold: str) -> int:
        return int(metrics.score_turn(db_id, sql, gold).ex) if sql.strip() else 0

    # 1. sanity: the stored final SQL must reproduce the stored EX
    agree = sum(score(run[k].db_id, run[k].output.sql or "", run[k].gold_sql) == run[k].ex for k in keys)
    out: dict = {
        "run_id": run_id,
        "turnos": len(keys),
        "comprobacion": {"coinciden": agree, "pct": round(100 * agree / len(keys), 2)},
    }
    if agree / len(keys) < 0.99:
        out["detenido"] = True
        return out, times

    ex0 = {k: int(run[k].ex) for k in keys}
    literal_status: Counter = Counter()
    turn_status: Counter = Counter()
    # ---------- simulation `final` ----------
    ex1, new_rec, replaced_turns, kinds = dict(ex0), {}, [], {}
    for k in keys:
        rec = run[k]
        sql = rec.output.sql or ""
        if not sql.strip():
            turn_status["sin_sql"] += 1
            continue
        t0 = time.perf_counter()
        new_sql, fixes = fix(rec.db_id, sql)
        times.append(1000 * (time.perf_counter() - t0))
        literal_status.update(f.status for f in fixes)
        for s in {f.status for f in fixes} or {"sin_literal"}:
            turn_status[s] += 1
        if new_sql != sql:
            reps = [f for f in fixes if f.status == "replaced"]
            kinds[k] = "solo_mayusculas" if all(f.literal.lower() == (f.value or "").lower() for f in reps) else "otro"
            exe = execute(db_path(rec.db_id, root), new_sql)
            ex1[k] = score(rec.db_id, new_sql, rec.gold_sql)
            new_rec[k] = replace(rec, output=replace(rec.output, sql=new_sql), execution=exe, ex=ex1[k])
            replaced_turns.append(k)
    wins = [k for k in replaced_turns if (ex0[k], ex1[k]) == (0, 1)]
    losses = [k for k in replaced_turns if (ex0[k], ex1[k]) == (1, 0)]

    def tally(ks) -> dict:
        return {
            "turnos": len(ks),
            "victorias": sum(k in wins for k in ks),
            "perdidas": sum(k in losses for k in ks),
            "sin_cambio_correctos": sum(ex0[k] == 1 and ex1[k] == 1 for k in ks),
            "sin_cambio_erroneos": sum(ex0[k] == 0 and ex1[k] == 0 for k in ks),
        }

    after = {k: new_rec.get(k, run[k]) for k in keys}
    t2 = [k for k in keys if k[1] >= 2]
    empty = lambda r: r.execution.ok and not r.execution.rows  # noqa: E731
    # what a stronger value search could still reach: wrong turns whose literals were not found in the column
    wrong_after = [k for k in t2 if ex1[k] == 0]
    unresolved = Counter()
    for k in wrong_after:
        sts = (
            {f.status for f in fix(run[k].db_id, run[k].output.sql or "")[1]}
            if (run[k].output.sql or "").strip()
            else set()
        )
        for s in ("no_match", "ambiguous", "no_table"):
            if s in sts:
                unresolved[s] += 1
    out["final"] = {
        "literales_por_estado": {s: literal_status.get(s, 0) for s in STATUSES},
        "turnos_por_estado": {s: turn_status.get(s, 0) for s in (*STATUSES, "sin_literal", "sin_sql")},
        "turnos_con_sustitucion": tally(replaced_turns),
        "por_tipo": {t: tally([k for k in replaced_turns if kinds[k] == t]) for t in ("solo_mayusculas", "otro")},
        "por_posicion": {p: tally([k for k in replaced_turns if position(k[1]) == p]) for p in POSITIONS},
        "delta_ex": {s: delta(ex0, ex1, s) for s in ("t2", "t1", "todos")},
        "errores_de_valor_t2": {
            "antes": sum(value_error(run[k]) for k in t2),
            "despues": sum(value_error(after[k]) for k in t2),
            "turnos_t2": len(t2),
        },
        "resultado_vacio": {"antes": sum(empty(run[k]) for k in keys), "despues": sum(empty(after[k]) for k in keys)},
        "errores_de_ejecucion": {
            "antes": sum(not run[k].execution.ok for k in keys),
            "despues": sum(not after[k].execution.ok for k in keys),
        },
        "erroneos_t2_con_literal_no_resuelto": {
            "turnos_erroneos_t2": len(wrong_after),
            **{s: unresolved.get(s, 0) for s in ("no_match", "ambiguous", "no_table")},
        },
    }

    # ---------- simulation `flujo`: the fixer before each execution, following the stored trace ----------
    ex2, path = dict(ex0), Counter()
    for k in keys:
        rec = run[k]
        chosen, label, _ = replay(
            rec,
            lambda s, rec=rec: fix(rec.db_id, s)[0],
            lambda s, rec=rec: execute(db_path(rec.db_id, root), s),
            True,
            True,
        )
        path[label] += 1
        if chosen != (rec.output.sql or ""):
            ex2[k] = score(rec.db_id, chosen, rec.gold_sql)
    out["flujo"] = {
        "turnos_por_camino": dict(sorted(path.items())),
        "victorias": sum((ex0[k], ex2[k]) == (0, 1) for k in keys),
        "perdidas": sum((ex0[k], ex2[k]) == (1, 0) for k in keys),
        "delta_ex": {s: delta(ex0, ex2, s) for s in ("t2", "t1", "todos")},
    }

    if cases_allowed:

        def case(k) -> dict:
            reps = [f for f in fix(run[k].db_id, run[k].output.sql)[1] if f.status == "replaced"]
            return {
                "dialogo": k[0],
                "turno": k[1],
                "pregunta": run[k].input["question"],
                "sustituciones": [f"{f.column}: '{f.literal}' → '{f.value}'" for f in reps],
            }

        out["casos"] = {"victorias": [case(k) for k in wins[:10]], "perdidas": [case(k) for k in losses[:10]]}
    return out, times


def markdown(d: dict) -> str:
    iv = lambda x: f"{x['delta_pp']:+.2f} ({x['ci_low_pp']:+.2f}; {x['ci_high_pp']:+.2f})"  # noqa: E731
    L = [
        "# Búsqueda de valores aplicada fuera de línea (análisis C, versión de Claude Code)",
        "",
        "Análisis *post hoc* y exploratorio, sin llamadas al modelo: `ValueFixer` se aplica al SQL ya generado, se vuelve a "
        "ejecutar y se puntúa con la métrica oficial. `ag` y `base` son la muestra de ajuste (SParC *train*); `g_ag` y `g_e2`, "
        "las ejecuciones de R21 (CoSQL *train*, solo agregados). IC del 95 % por *bootstrap* pareado por diálogo.",
        "",
        "## Comprobación previa",
        "",
        "| Ejecución | Turnos | El SQL guardado reproduce el EX guardado |",
        "|---|---:|---:|",
    ]
    for n, x in d["ejecuciones"].items():
        L.append(f"| {n} | {x['turnos']} | {x['comprobacion']['coinciden']} ({x['comprobacion']['pct']} %) |")
    L += [
        "",
        "## Simulación sobre el SQL final (criterios C1 y C2)",
        "",
        "| Ejecución | Literales: exactos / sustituidos / sin coincidencia / ambiguos / sin tabla | Turnos con sustitución | Victorias | Pérdidas | ΔEX t ≥ 2 (IC) | ΔEX todos (IC) | Errores de valor t ≥ 2: antes → después | Vacíos: antes → después |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for n, x in d["ejecuciones"].items():
        f, s = x["final"], x["final"]["literales_por_estado"]
        t = f["turnos_con_sustitucion"]
        L.append(
            f"| {n} | {s['exact']} / {s['replaced']} / {s['no_match']} / {s['ambiguous']} / {s['no_table']} | {t['turnos']} | {t['victorias']} | {t['perdidas']} | "
            f"{iv(f['delta_ex']['t2'])} | {iv(f['delta_ex']['todos'])} | {f['errores_de_valor_t2']['antes']} → {f['errores_de_valor_t2']['despues']} | {f['resultado_vacio']['antes']} → {f['resultado_vacio']['despues']} |"
        )
    L += [
        "",
        "**Turnos con sustitución, por tipo y posición (victorias / pérdidas / sin cambio).**",
        "",
        "| Ejecución | Solo mayúsculas | Otro (espacios) | t = 1 | t = 2 | t = 3 | t ≥ 4 |",
        "|---|---|---|---|---|---|---|",
    ]
    cell = lambda t: f"{t['victorias']} / {t['perdidas']} / {t['sin_cambio_correctos'] + t['sin_cambio_erroneos']}"  # noqa: E731
    for n, x in d["ejecuciones"].items():
        f = x["final"]
        L.append(
            f"| {n} | {cell(f['por_tipo']['solo_mayusculas'])} | {cell(f['por_tipo']['otro'])} | "
            + " | ".join(cell(f["por_posicion"][p]) for p in POSITIONS)
            + " |"
        )
    L += [
        "",
        "**Lo que queda fuera del alcance de la búsqueda exacta (turnos erróneos t ≥ 2 tras aplicarla).**",
        "",
        "| Ejecución | Turnos erróneos t ≥ 2 | Con literal sin coincidencia | Con literal ambiguo | Con columna sin tabla resuelta |",
        "|---|---:|---:|---:|---:|",
    ]
    for n, x in d["ejecuciones"].items():
        u = x["final"]["erroneos_t2_con_literal_no_resuelto"]
        L.append(f"| {n} | {u['turnos_erroneos_t2']} | {u['no_match']} | {u['ambiguous']} | {u['no_table']} |")
    L += [
        "",
        "## Simulación en el punto del flujo donde actúa la configuración",
        "",
        "La búsqueda se aplica a cada SQL antes de ejecutarlo, siguiendo la traza guardada. Si un SQL corregido deja de dar "
        "resultado vacío, el flujo se detiene ahí (se evita la corrección o el escalado). Cuando el SQL cambia pero el flujo "
        "habría seguido con llamadas que no se hicieron, el turno se marca como no simulable y se usa el SQL final corregido.",
        "",
        "| Ejecución | ΔEX t ≥ 2 (IC) | ΔEX todos (IC) | Victorias | Pérdidas | Correcciones evitadas | Escalados evitados | SQL aceptado corregido | Final corregido | No simulables |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for n, x in d["ejecuciones"].items():
        f, p = x["flujo"], x["flujo"]["turnos_por_camino"]
        L.append(
            f"| {n} | {iv(f['delta_ex']['t2'])} | {iv(f['delta_ex']['todos'])} | {f['victorias']} | {f['perdidas']} | {p.get('evita_correccion', 0)} | {p.get('evita_escalado', 0)} | "
            f"{p.get('sql_aceptado_corregido', 0)} | {p.get('final_corregido', 0)} | {p.get('no_simulable', 0)} |"
        )
    for n, x in d["ejecuciones"].items():
        if "casos" in x:
            for kind in ("victorias", "perdidas"):
                if x["casos"][kind]:
                    L += ["", f"**Casos de `{n}`: {kind} (hasta 10).**", ""]
                    L += [
                        f"- Diálogo {c['dialogo']}, turno {c['turno']}: «{c['pregunta']}». {'; '.join(c['sustituciones'])}."
                        for c in x["casos"][kind]
                    ]
    c = d["criterios"]
    L += [
        "",
        "## Criterios fijados de antemano",
        "",
        f"C1 (en las cuatro ejecuciones, ΔEX t ≥ 2 ≥ 0 y pérdidas ≤ victorias): {'verdadero' if c['C1'] else 'falso'}.",
        f"C2 (en `g_e2`, límite inferior del IC de ΔEX t ≥ 2 ≥ 0): {'verdadero' if c['C2'] else 'falso'}.",
        "",
        "## Límites",
        "",
        "- Los turnos posteriores conservan el historial de la ejecución original: un SQL corregido no se propaga al estado.",
        "- La simulación del flujo no reproduce las llamadas que el modelo habría hecho tras un SQL distinto (turnos no simulables).",
        "- La búsqueda solo trata comparaciones `=`, `!=` e `IN` entre una columna y un literal de texto, con coincidencia insensible a mayúsculas y espacios.",
        "- EX se calcula con `score_turn`, como en el arnés. Los tiempos del buscador están en `valores_tiempo.json` (no deterministas).",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    data: dict = {"ejecuciones": {}}
    timing = {}
    for name, (run_id, root, cases) in TARGETS.items():
        data["ejecuciones"][name], ts = analyse(name, run_id, root, cases)
        if ts:
            ts.sort()
            timing[name] = {
                "mediana_ms": round(statistics.median(ts), 2),
                "p95_ms": round(ts[int(0.95 * (len(ts) - 1))], 2),
                "turnos": len(ts),
            }
    runs = data["ejecuciones"]
    if not any(r.get("detenido") for r in runs.values()):
        data["criterios"] = {
            "C1": all(
                r["final"]["delta_ex"]["t2"]["delta_pp"] >= 0
                and r["final"]["turnos_con_sustitucion"]["perdidas"]
                <= r["final"]["turnos_con_sustitucion"]["victorias"]
                for r in runs.values()
            ),
            "C2": runs["g_e2"]["final"]["delta_ex"]["t2"]["ci_low_pp"] >= 0,
        }
        (OUT / "valores.md").write_text(markdown(data))
    dump("valores.json", data)
    (OUT / "valores_tiempo.json").write_text(json.dumps(timing, indent=1) + "\n")
    print(json.dumps({n: r["comprobacion"] for n, r in runs.items()}), re.sub(r"\s+", " ", json.dumps(timing)))
