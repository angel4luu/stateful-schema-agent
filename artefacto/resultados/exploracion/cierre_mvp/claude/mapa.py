# ruff: noqa: E501  (tablas en Markdown: una fila por línea)
"""Analysis A (Claude Code's version): joint error map of MVP-4 and MVP-5 on the tuning sample.

Usage, from artefacto/:  python resultados/exploracion/cierre_mvp/claude/mapa.py [--repeat RUN_ID ...]
Writes mapa.json and mapa.md next to this file. No model calls.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter

import sqlglot
from comun import MVP, OUT, TUNING, VARIANTS, Key, Run, delta, dump, ex_of, load_tuning, position
from sqlglot import exp

from schema_agent.fewshot.errors import ORDEN, clasificar, componentes, enmascarar, selection_error
from schema_agent.inherit.heritage import overinherited, underinherited
from schema_agent.scale.ratio import turn_input_tokens

POSITIONS = ("1", "2", "3", "≥4")
MECHANISMS = (
    "mismo_sql", "no_comparable", "solo_literal", "tablas_distintas", "condicion_anadida", "condicion_quitada",
    "columna_anadida", "columna_quitada", "distinct_anadido", "distinct_quitado", "agregacion_anadida",
    "agregacion_quitada", "orden_agrupacion_distinto", "otro",
)  # fmt: skip


def category(rec, with_subschema: bool) -> str:
    return clasificar(rec, with_subschema)[0]


def heritage(run: Run, k: Key) -> bool:
    rec = run[k]
    return overinherited(rec) or underinherited(rec, run.get((k[0], k[1] - 1)))


def selection(run: Run, k: Key) -> bool:
    return selection_error(run[k], True)


TARGETS = {"herencia": heritage, "seleccion": selection}
TARGET_OF = {"mvp4": "herencia", "mvp5": "seleccion"}


def wins_losses(a: Run, b: Run, sub_a: bool, sub_b: bool) -> dict:
    """b against a. A win is a turn wrong in a and right in b; its category is a's error. A loss: b's new error."""
    out: dict = {"por_posicion": {}, "victorias_por_categoria": {}, "perdidas_por_categoria": {}}
    wins = [k for k in a if a[k].ex == 0 and b[k].ex == 1]
    losses = [k for k in a if a[k].ex == 1 and b[k].ex == 0]
    for p in POSITIONS:
        n = sum(position(k[1]) == p for k in a)
        w = sum(position(k[1]) == p for k in wins)
        lo = sum(position(k[1]) == p for k in losses)
        out["por_posicion"][p] = {"n": n, "victorias": w, "perdidas": lo, "neto_pp": round(100 * (w - lo) / n, 2)}
    for scope, keep in (("t2", lambda k: k[1] >= 2), ("t1", lambda k: k[1] == 1)):
        cw = Counter(category(a[k], sub_a) for k in wins if keep(k))
        cl = Counter(category(b[k], sub_b) for k in losses if keep(k))
        out["victorias_por_categoria"][scope] = {c: cw.get(c, 0) for c in ORDEN}
        out["perdidas_por_categoria"][scope] = {c: cl.get(c, 0) for c in ORDEN}
    n2 = sum(k[1] >= 2 for k in a)
    w2, l2 = sum(k[1] >= 2 for k in wins), sum(k[1] >= 2 for k in losses)
    out["t2"] = {"n": n2, "victorias": w2, "perdidas": l2, "neto_pp": round(100 * (w2 - l2) / n2, 2)}
    out["delta_ex"] = {s: delta(ex_of(a), ex_of(b), s) for s in ("t2", "t1", "todos")}
    return out


def target_table(base: Run, var: Run, fn) -> dict:
    t2 = [k for k in base if k[1] >= 2]
    b_t = {k for k in t2 if fn(base, k)}
    v_t = {k for k in t2 if fn(var, k)}
    b_ok = [k for k in t2 if base[k].ex == 1]
    fixed = sum(var[k].ex == 1 for k in b_t)
    broken = [k for k in b_ok if var[k].ex == 0]
    broken_t = sum(k in v_t for k in broken)
    return {
        "base_con_error_objetivo": len(b_t),
        "variante_con_error_objetivo": len(v_t),
        "reparados": fixed,
        "reparados_pct": round(100 * fixed / len(b_t), 1) if b_t else None,
        "base_correctos": len(b_ok),
        "rotos": len(broken),
        "rotos_pct": round(100 * len(broken) / len(b_ok), 1),
        "rotos_con_error_objetivo": broken_t,
        "rotos_fuera_del_objetivo": len(broken) - broken_t,
        "errores_objetivo_nuevos": len(v_t - b_t),
        "neto_objetivo": fixed - broken_t,
    }


def _parse(sql: str):
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except Exception:  # noqa: BLE001
        return None
    return tree if isinstance(tree, exp.Select) else None


def _has_agg(tree: exp.Select) -> bool:
    return bool(tree.args.get("group")) or any(e.find(exp.AggFunc) is not None for e in tree.expressions)


def mechanism(sql_a: str, sql_b: str) -> set[str]:
    """Gold-free structural difference of b against a (multi-label)."""
    a, b = (sql_a or "").strip(), (sql_b or "").strip()
    norm = lambda s: re.sub(r"\s+", " ", s.lower()).rstrip(";").strip()  # noqa: E731
    if norm(a) == norm(b):
        return {"mismo_sql"}
    ca, cb, ta, tb = componentes(a), componentes(b), _parse(a), _parse(b)
    if ca is None or cb is None or ta is None or tb is None:
        return {"no_comparable"}
    ma, mb = enmascarar(a), enmascarar(b)
    if ma and mb and ma[0] == mb[0] and ma[1] != mb[1]:
        return {"solo_literal"}
    out = set()
    if ca["tablas"] != cb["tablas"]:
        out.add("tablas_distintas")
    if cb["where"] - ca["where"]:
        out.add("condicion_anadida")
    if ca["where"] - cb["where"]:
        out.add("condicion_quitada")
    if set(cb["select"]) - set(ca["select"]):
        out.add("columna_anadida")
    if set(ca["select"]) - set(cb["select"]):
        out.add("columna_quitada")
    da, db = bool(ta.args.get("distinct")), bool(tb.args.get("distinct"))
    if db and not da:
        out.add("distinct_anadido")
    if da and not db:
        out.add("distinct_quitado")
    ga, gb = _has_agg(ta), _has_agg(tb)
    if gb and not ga:
        out.add("agregacion_anadida")
    if ga and not gb:
        out.add("agregacion_quitada")
    if ca["resto"] != cb["resto"]:
        out.add("orden_agrupacion_distinto")
    return out or {"otro"}


def mechanisms(base: Run, var: Run) -> dict:
    out = {}
    for name, cond in (("perdidas", (1, 0)), ("victorias", (0, 1))):
        keys = [k for k in base if k[1] >= 2 and (base[k].ex, var[k].ex) == cond]
        c = Counter(m for k in keys for m in mechanism(base[k].output.sql, var[k].output.sql))
        out[name] = {"n": len(keys), **{m: c.get(m, 0) for m in MECHANISMS}}
    return out


def flow(run: Run) -> dict:
    n = len(run)
    ag = [r.output.details.get("agentic") or {} for r in run.values()]
    return {
        "escalados_pct": round(100 * sum("escalated" in a for a in ag) / n, 2),
        "con_intento_de_correccion_pct": round(100 * sum(a.get("correction") is not None for a in ag) / n, 2),
        "corregidos_pct": round(100 * sum(a.get("reason") == "corrected" for a in ag) / n, 2),
        "tokens_entrada_por_turno": round(sum(turn_input_tokens(r) for r in run.values()) / n, 1),
        "errores_de_ejecucion_pct": round(100 * sum(not r.execution.ok for r in run.values()) / n, 2),
        "resultado_vacio_pct": round(100 * sum(r.execution.ok and not r.execution.rows for r in run.values()) / n, 2),
        "ex_t2_pct": round(
            100 * sum(r.ex for r in run.values() if r.turn >= 2) / sum(r.turn >= 2 for r in run.values()), 2
        ),
        "ex_t1_pct": round(
            100 * sum(r.ex for r in run.values() if r.turn == 1) / sum(r.turn == 1 for r in run.values()), 2
        ),
    }


def build(repeats: list[str]) -> dict:
    runs = load_tuning(repeats)
    base = runs["base"]
    reps = [n for n in runs if n.startswith("rep")]
    t2 = sorted(k for k in base if k[1] >= 2)
    out: dict = {
        "runs": {**TUNING, **{f"rep{i}": r for i, r in enumerate(repeats, 1)}},
        "turnos": len(base),
        "turnos_t2": len(t2),
    }

    # 1 and 8: wins and losses against the baseline; the state against Ag
    out["victorias_perdidas"] = {v: wins_losses(base, runs[v], True, True) for v in VARIANTS}
    out["estado_frente_a_ag"] = wins_losses(runs["ag"], base, False, True)
    out["suelo_de_ruido"] = {r: wins_losses(base, runs[r], True, True) for r in reps} or None

    # 2: target hit rate (each variant against both targets)
    out["objetivo"] = {
        t: {v: target_table(base, runs[v], fn) for v in VARIANTS + tuple(reps)} for t, fn in TARGETS.items()
    }

    # 3: systematic or scattered
    lost = {v: {k for k in t2 if base[k].ex == 1 and runs[v][k].ex == 0} for v in VARIANTS}
    won = {v: {k for k in t2 if base[k].ex == 0 and runs[v][k].ex == 1} for v in VARIANTS}
    sysd: dict = {}
    for m, vs in MVP.items():
        for name, sets in (("perdidas", lost), ("victorias", won)):
            c = Counter(sum(k in sets[v] for v in vs) for k in t2)
            sysd.setdefault(m, {})[name] = {"en_1": c[1], "en_2": c[2], "en_3": c[3], "union": c[1] + c[2] + c[3]}
        sysd[m]["perdidas_compartidas_pct"] = {
            v: round(100 * sum(any(k in lost[o] for o in vs if o != v) for k in lost[v]) / len(lost[v]), 1) for v in vs
        }
        sysd[m]["victorias_compartidas_pct"] = {
            v: round(100 * sum(any(k in won[o] for o in vs if o != v) for k in won[v]) / len(won[v]), 1) for v in vs
        }
    u = {
        m: {"p": set().union(*(lost[v] for v in vs)), "v": set().union(*(won[v] for v in vs))} for m, vs in MVP.items()
    }
    sysd["entre_mvp"] = {
        "reparados_por_ambos": len(u["mvp4"]["v"] & u["mvp5"]["v"]),
        "rotos_por_ambos": len(u["mvp4"]["p"] & u["mvp5"]["p"]),
        "reparados_solo_mvp4": len(u["mvp4"]["v"] - u["mvp5"]["v"]),
        "reparados_solo_mvp5": len(u["mvp5"]["v"] - u["mvp4"]["v"]),
        "rotos_solo_mvp4": len(u["mvp4"]["p"] - u["mvp5"]["p"]),
        "rotos_solo_mvp5": len(u["mvp5"]["p"] - u["mvp4"]["p"]),
    }
    out["sistematico"] = sysd

    # 4: stability over the seven Ag+E2 runs
    seven = ("base", *VARIANTS)
    stab: dict = {}
    for scope, keys in (("t2", t2), ("t1", sorted(k for k in base if k[1] == 1))):
        hist = Counter(sum(runs[n][k].ex for n in seven) for k in keys)
        wrong_all = Counter(
            category(base[k], True) for k in keys if hist is not None and sum(runs[n][k].ex for n in seven) == 0
        )
        stab[scope] = {
            "n": len(keys),
            "correctos_en_las_7": hist[7],
            "erroneos_en_las_7": hist[0],
            "mixtos": sum(hist[i] for i in range(1, 7)),
            "aciertos_de_7": {str(i): hist[i] for i in range(8)},
            "erroneos_en_las_7_por_categoria": {c: wrong_all.get(c, 0) for c in ORDEN},
        }
        base_wrong = [k for k in keys if base[k].ex == 0]
        stab[scope]["errores_base"] = len(base_wrong)
        stab[scope]["errores_base_nunca_reparados"] = hist[0]
        stab[scope]["errores_base_reparados_por_alguna"] = len(base_wrong) - hist[0]
    out["estabilidad"] = stab

    # 5: ceilings with gold
    exb = ex_of(base)
    oracle = lambda names: {k: max(runs[n][k].ex for n in names) for k in base}  # noqa: E731
    ceil = {f"base+{v}": delta(exb, oracle(("base", v))) for v in VARIANTS}
    for m, vs in MVP.items():
        ceil[f"base+{m}"] = delta(exb, oracle(("base", *vs)))
    ceil["las_7"] = delta(exb, oracle(seven))
    if reps:
        ceil["base+repeticiones"] = delta(exb, oracle(("base", *reps)))
    out["techos_con_oro"] = ceil

    # 6 and 7
    out["mecanismo"] = {v: mechanisms(base, runs[v]) for v in VARIANTS + tuple(reps)}
    out["flujo"] = {n: flow(r) for n, r in runs.items()}

    # 9: same input, same output? Turns of MVP-4 where the module did not act, with the baseline's history, called anew
    det: dict = {}
    for v in MVP["mvp4"]:
        same_in = [
            k
            for k in base
            if not (runs[v][k].output.details.get("inherit") or {}).get("applied")
            and not (runs[v][k].output.details.get("inherit") or {}).get("reused")
            and (base[k].input.get("previous_predicted_sql") or [])
            == (runs[v][k].input.get("previous_predicted_sql") or [])
        ]
        det[v] = {
            "turnos_con_la_misma_entrada": len(same_in),
            "mismo_sql": sum((base[k].output.sql or "") == (runs[v][k].output.sql or "") for k in same_in),
            "mismo_ex": sum(base[k].ex == runs[v][k].ex for k in same_in),
        }
    out["determinismo"] = det

    # criteria
    crit: dict = {}
    for m, vs in MVP.items():
        best = max(vs, key=lambda v: out["victorias_perdidas"][v]["delta_ex"]["t2"]["delta_pp"])
        t = out["objetivo"][TARGET_OF[m]][best]
        crit[m] = {
            "objetivo": TARGET_OF[m],
            "mejor_variante": best,
            "neto_objetivo": t["neto_objetivo"],
            "reparados_objetivo": t["reparados"],
            "rotos_fuera_del_objetivo": t["rotos_fuera_del_objetivo"],
            "A1": t["neto_objetivo"] > 0 and t["rotos_fuera_del_objetivo"] <= t["reparados"],
            "A2_perdidas_compartidas_pct": sysd[m]["perdidas_compartidas_pct"],
        }
    out["criterios"] = crit
    return out


def markdown(d: dict) -> str:
    L: list[str] = ["# Mapa conjunto de errores de MVP-4 y MVP-5 (análisis A, versión de Claude Code)", ""]
    L += [
        "Análisis *post hoc* y exploratorio sobre la muestra de ajuste (225 diálogos, "
        f"{d['turnos']} turnos; {d['turnos_t2']} con t ≥ 2). Línea base: Ag+E2. Sin llamadas al modelo. "
        "Los IC son del 95 %, por *bootstrap* pareado por diálogo (10 000 remuestras, semilla 2026).",
        "",
        "## 1. ΔEX, victorias y pérdidas frente a Ag+E2",
        "",
        "| Ejecución | ΔEX t ≥ 2 (IC) | Vict. t ≥ 2 | Pérd. t ≥ 2 | ΔEX t = 1 (IC) | Neto t=1 | t=2 | t=3 | t≥4 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    rows = {**d["victorias_perdidas"], **(d["suelo_de_ruido"] or {})}
    iv = lambda x: f"{x['delta_pp']:+.2f} ({x['ci_low_pp']:+.2f}; {x['ci_high_pp']:+.2f})"  # noqa: E731
    for v, x in rows.items():
        pp = x["por_posicion"]
        L.append(
            f"| {v} | {iv(x['delta_ex']['t2'])} | {x['t2']['victorias']} | {x['t2']['perdidas']} | {iv(x['delta_ex']['t1'])} | "
            + " | ".join(f"{pp[p]['neto_pp']:+.1f}" for p in POSITIONS)
            + " |"
        )
    x = d["estado_frente_a_ag"]
    L += [
        "",
        f"Referencia, Ag+E2 frente a Ag: ΔEX t ≥ 2 {iv(x['delta_ex']['t2'])}, {x['t2']['victorias']} victorias y "
        f"{x['t2']['perdidas']} pérdidas.",
        "",
    ]
    if d["suelo_de_ruido"] is None:
        L += ["No hay repeticiones de la línea base: el suelo de ruido entre ejecuciones no se conoce.", ""]
    for name, key in (
        ("Victorias: categoría del error de la línea base que desaparece", "victorias_por_categoria"),
        ("Pérdidas: categoría del error nuevo", "perdidas_por_categoria"),
    ):
        L += [f"**{name} (t ≥ 2).**", "", "| Ejecución | " + " | ".join(ORDEN) + " |", "|---|" + "---:|" * len(ORDEN)]
        for v, x in rows.items():
            L.append(f"| {v} | " + " | ".join(str(x[key]["t2"][c]) for c in ORDEN) + " |")
        L.append("")
    L += ["## 2. Tasa de acierto sobre el error objetivo (t ≥ 2)", ""]
    for t, tab in d["objetivo"].items():
        L += [
            f"**Objetivo: errores de {t}.**",
            "",
            "| Variante | Base con error | Reparados | Base correctos | Rotos | Rotos con error objetivo | Errores objetivo nuevos | Con error (variante) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for v, x in tab.items():
            L.append(
                f"| {v} | {x['base_con_error_objetivo']} | {x['reparados']} ({x['reparados_pct']} %) | {x['base_correctos']} | "
                f"{x['rotos']} ({x['rotos_pct']} %) | {x['rotos_con_error_objetivo']} | {x['errores_objetivo_nuevos']} | {x['variante_con_error_objetivo']} |"
            )
        L.append("")
    s = d["sistematico"]
    L += [
        "## 3. Efecto sistemático o disperso (t ≥ 2)",
        "",
        "| MVP | Pérdidas en 1 / 2 / 3 variantes | Victorias en 1 / 2 / 3 variantes | Pérdidas compartidas por variante (%) |",
        "|---|---|---|---|",
    ]
    for m in MVP:
        p, w = s[m]["perdidas"], s[m]["victorias"]
        L.append(
            f"| {m} | {p['en_1']} / {p['en_2']} / {p['en_3']} | {w['en_1']} / {w['en_2']} / {w['en_3']} | "
            + ", ".join(f"{k}: {v}" for k, v in s[m]["perdidas_compartidas_pct"].items())
            + " |"
        )
    e = s["entre_mvp"]
    L += [
        "",
        f"Entre MVP: {e['reparados_por_ambos']} turnos reparados por alguna variante de cada MVP "
        f"({e['reparados_solo_mvp4']} solo por MVP-4, {e['reparados_solo_mvp5']} solo por MVP-5); {e['rotos_por_ambos']} rotos por "
        f"alguna de cada uno ({e['rotos_solo_mvp4']} solo por MVP-4, {e['rotos_solo_mvp5']} solo por MVP-5).",
        "",
    ]
    L += [
        "## 4. Estabilidad en las siete ejecuciones de Ag+E2",
        "",
        "| Turnos | n | Correctos en las 7 | Erróneos en las 7 | Mixtos | Errores de la base | Reparados por alguna variante |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for sc, x in d["estabilidad"].items():
        L.append(
            f"| {sc} | {x['n']} | {x['correctos_en_las_7']} | {x['erroneos_en_las_7']} | {x['mixtos']} | {x['errores_base']} | {x['errores_base_reparados_por_alguna']} |"
        )
    x = d["estabilidad"]["t2"]
    L += [
        "",
        "Aciertos de 7 (t ≥ 2): " + ", ".join(f"{i}: {x['aciertos_de_7'][str(i)]}" for i in range(8)) + ".",
        "Erróneos en las 7 por categoría (t ≥ 2): "
        + ", ".join(f"{c}: {n}" for c, n in x["erroneos_en_las_7_por_categoria"].items() if n)
        + ".",
        "",
    ]
    L += [
        "## 5. Techos con el SQL de referencia (oráculo; no alcanzables en ejecución)",
        "",
        "| Combinación | EX t ≥ 2 | ΔEX frente a la base (IC) |",
        "|---|---:|---:|",
    ]
    for k, x in d["techos_con_oro"].items():
        L.append(f"| {k} | {x['ex_b_pct']:.2f} % | {iv(x)} |")
    L += ["", "## 6. Mecanismo de las pérdidas y victorias, sin oro (t ≥ 2; etiquetas no excluyentes)", ""]
    for name in ("perdidas", "victorias"):
        L += [
            f"**{name.capitalize()}.**",
            "",
            "| Variante | n | " + " | ".join(MECHANISMS) + " |",
            "|---|---:|" + "---:|" * len(MECHANISMS),
        ]
        for v, x in d["mecanismo"].items():
            L.append(f"| {v} | {x[name]['n']} | " + " | ".join(str(x[name][m]) for m in MECHANISMS) + " |")
        L.append("")
    L += [
        "## 7. Efectos en el flujo (todos los turnos)",
        "",
        "| Ejecución | EX t ≥ 2 | EX t = 1 | Escalados | Corregidos | Errores de ejecución | Resultado vacío | Tokens de entrada/turno |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for n, x in d["flujo"].items():
        L.append(
            f"| {n} | {x['ex_t2_pct']} % | {x['ex_t1_pct']} % | {x['escalados_pct']} % | {x['corregidos_pct']} % | {x['errores_de_ejecucion_pct']} % | {x['resultado_vacio_pct']} % | {x['tokens_entrada_por_turno']} |"
        )
    L += [
        "",
        "## 8. Misma entrada, misma salida",
        "",
        "Turnos de MVP-4 en los que el módulo no actuó, con el mismo historial que la línea base y llamada nueva al modelo.",
        "",
        "| Variante | Turnos con la misma entrada | Mismo SQL | Mismo EX |",
        "|---|---:|---:|---:|",
    ]
    for v, x in d["determinismo"].items():
        L.append(f"| {v} | {x['turnos_con_la_misma_entrada']} | {x['mismo_sql']} | {x['mismo_ex']} |")
    L += [
        "",
        "## Criterios fijados de antemano",
        "",
        "| MVP | Objetivo | Mejor variante | Neto en el objetivo | Reparados | Rotos fuera del objetivo | A1 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for m, c in d["criterios"].items():
        L.append(
            f"| {m} | {c['objetivo']} | {c['mejor_variante']} | {c['neto_objetivo']:+d} | {c['reparados_objetivo']} | {c['rotos_fuera_del_objetivo']} | {'verdadero' if c['A1'] else 'falso'} |"
        )
    L += [
        "",
        "A2 (porcentaje de las pérdidas de cada variante compartidas con otra del mismo MVP): sección 3.",
        "",
        "## Límites",
        "",
        "- Cada ejecución tiene su propio historial predicho: un turno roto puede deberse a un turno anterior distinto.",
        "- Solo hay una ejecución de la línea base. La decodificación usa temperatura 0 y, en los turnos de MVP-4 con la misma entrada que la línea base (sección 8), el SQL se repite: las diferencias entre ejecuciones se atribuyen al cambio de la entrada, no al muestreo.",
        "- Las categorías provienen de reglas sobre el SQL (`clasificar`), no de una revisión manual.",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", action="append", default=[])
    data = build(ap.parse_args().repeat)
    dump("mapa.json", data)
    (OUT / "mapa.md").write_text(markdown(data))
