# ruff: noqa: E501  (tablas en Markdown: una fila por línea)
"""Analysis B (Claude Code's version): can a gold-free rule recover the modules' losses?

Every policy picks, per turn, the stored output of one of the seven Ag+E2 runs (base, r1-r3, ej1-ej3) using only
information available at run time. Rules are chosen on four folds of dialogues and scored on the fifth (pooled).
Each family includes «always base», so a family may choose to change nothing.

Usage, from artefacto/:  python resultados/exploracion/cierre_mvp/claude/politicas.py
"""

from __future__ import annotations

import itertools
import json
import random
import re
from collections import Counter

from comun import MVP, OUT, TUNING, VARIANTS, delta, dump, load_tuning
from mapa import mechanism

CUE = re.compile(
    r"\b(these|those|them|their|they|its|it|that|this|also|same|such|ones|each of|of them|among|above|"
    r"previous|mentioned|listed|he|she|his|her)\b",
    re.I,
)  # copied from resultados/exploracion/diseno/diseno.py
SEVEN = ("base", *VARIANTS)
FOLDS = 5
SEED = 2026
SPLIT_SEEDS = tuple(range(2026, 2046))  # robustness: 20 different partitions into folds
FAMILIES = {
    "F0": "módulo siempre (referencia)",
    "F1": "compuerta antes de generar (1 generación)",
    "F2": "selector tras generar (2 generaciones)",
    "F3": "voto por resultado de ejecución (3 a 7 generaciones)",
    "F4": "reglas de hasta dos condiciones de F1 y F2 (1 o 2 generaciones)",
    "F5": "fuera del encargo: acuerdo con otra variante del mismo módulo, sola o con otra condición (4 generaciones)",
}


def bits(keys, pred) -> int:
    out = 0
    for i, k in enumerate(keys):
        if pred(k):
            out |= 1 << i
    return out


def result_of(rec):
    e = rec.execution
    if not e.ok:
        return None
    return json.dumps(sorted(json.dumps(r, sort_keys=True, default=str) for r in (e.rows or [])))


def build() -> dict:
    runs = load_tuning()
    base = runs["base"]
    keys = sorted(base)  # all 780 turns; policies act on every turn, the indicator is t >= 2
    idx = {k: i for i, k in enumerate(keys)}
    full = (1 << len(keys)) - 1
    t2 = bits(keys, lambda k: k[1] >= 2)
    n_t2 = t2.bit_count()
    dialogues = sorted({k[0] for k in keys})
    res = {n: {k: result_of(runs[n][k]) for k in keys} for n in SEVEN}

    def agree(a, b) -> bool:
        return a is not None and a == b

    ex = {n: bits(keys, lambda k, n=n: runs[n][k].ex == 1) for n in SEVEN}
    pos = {v: ex[v] & ~ex["base"] & full for v in VARIANTS}  # switching to v wins
    neg = {v: ex["base"] & ~ex[v] & full for v in VARIANTS}  # switching to v loses

    # ---------- features ----------
    def det(n, k):
        return runs[n][k].output.details

    q = {k: base[k].input["question"] for k in keys}
    pre: dict[str, dict] = {
        "turno": {k: k[1] for k in keys},
        "palabras": {k: len(q[k].split()) for k in keys},
        "anafora": {k: bool(CUE.search(q[k])) for k in keys},
        "tablas_esquema": {k: (det("base", k).get("schema_size") or {}).get("tables", 0) for k in keys},
        "elementos_estado": {k: len((det("base", k).get("state") or {}).get("items") or []) for k in keys},
    }
    cos: dict[str, dict] = {}
    for v in MVP["mvp5"]:
        top, margin = {}, {}
        for k in keys:
            items = ((det(v, k).get("fewshot") or {}).get("retrieval") or {}).get("items") or []
            cs = sorted((i["cosine"] for i in items), reverse=True)
            top[k] = cs[0] if cs else 0.0
            margin[k] = cs[0] - cs[-1] if cs else 0.0
        cos[v] = {"coseno_max": top, "margen_coseno": margin}

    def grid(values: dict) -> list:
        vals = sorted(values[k] for k in keys if k[1] >= 2)
        if all(isinstance(x, bool) for x in vals):
            return [True]
        return sorted({vals[int(len(vals) * p)] for p in (0.2, 0.4, 0.6, 0.8)})

    def pre_conditions(v: str) -> list[tuple[str, int]]:
        feats = dict(pre)
        if v in cos:
            feats.update(cos[v])
        out = []
        for name, vals in feats.items():
            for th in grid(vals):
                if th is True:
                    out.append((f"{name}", bits(keys, lambda k, vals=vals: vals[k])))
                    out.append((f"no {name}", bits(keys, lambda k, vals=vals: not vals[k])))
                else:
                    out.append((f"{name} >= {th:.3g}", bits(keys, lambda k, vals=vals, th=th: vals[k] >= th)))
                    out.append((f"{name} < {th:.3g}", bits(keys, lambda k, vals=vals, th=th: vals[k] < th)))
        return out

    def post_conditions(v: str) -> list[tuple[str, int]]:
        B, V = base, runs[v]
        empty = lambda r: r.execution.ok and not r.execution.rows  # noqa: E731
        bad = lambda r: (not r.execution.ok) or empty(r)  # noqa: E731
        esc = lambda r: "escalated" in (r.output.details.get("agentic") or {})  # noqa: E731
        ln = lambda r: len(r.output.sql or "")  # noqa: E731
        nrows = lambda r: len(r.execution.rows or [])  # noqa: E731
        differ = {k for k in keys if res["base"][k] != res[v][k]}
        dis = bits(keys, lambda k: k in differ)
        mech = {k: mechanism(B[k].output.sql, V[k].output.sql) for k in differ}
        has = lambda label: bits(keys, lambda k: k in differ and label in mech[k])  # noqa: E731
        sib = [o for m in MVP.values() if v in m for o in m if o != v]
        c = [
            ("base vacía o con error y variante no", bits(keys, lambda k: bad(B[k]) and not bad(V[k]))),
            ("base con error y variante no", bits(keys, lambda k: not B[k].execution.ok and V[k].execution.ok)),
            ("difieren", dis),
            ("difieren y variante más corta", dis & bits(keys, lambda k: ln(V[k]) < ln(B[k]))),
            ("difieren y variante más larga", dis & bits(keys, lambda k: ln(V[k]) > ln(B[k]))),
            ("difieren y base escalada, variante no", dis & bits(keys, lambda k: esc(B[k]) and not esc(V[k]))),
            ("difieren y variante sin escalar", dis & bits(keys, lambda k: not esc(V[k]))),
            (
                "difieren y base con intento de corrección",
                dis & bits(keys, lambda k: (det("base", k).get("agentic") or {}).get("correction") is not None),
            ),
            ("difieren y variante con menos filas", dis & bits(keys, lambda k: nrows(V[k]) < nrows(B[k]))),
            ("difieren y variante con más filas", dis & bits(keys, lambda k: nrows(V[k]) > nrows(B[k]))),
            ("difieren y variante añade columnas", has("columna_anadida")),
            ("difieren y variante no añade columnas", dis & ~has("columna_anadida") & full),
            ("difieren y variante quita columnas", has("columna_quitada")),
            ("difieren y variante añade condiciones", has("condicion_anadida")),
            ("difieren y variante quita condiciones", has("condicion_quitada")),
            ("difieren y tablas distintas", has("tablas_distintas")),
            ("difieren y mismas tablas", dis & ~has("tablas_distintas") & full),
            ("difieren y variante añade agregación", has("agregacion_anadida")),
            ("difieren y variante quita agregación", has("agregacion_quitada")),
            # acuerdo con otra variante del mismo MVP (un error de ejecución no cuenta como acuerdo)
            (
                "difieren y un hermano coincide con la variante",
                dis & bits(keys, lambda k: any(agree(res[v][k], res[o][k]) for o in sib)),
            ),
            (
                "difieren y todos los hermanos coinciden con la variante",
                dis & bits(keys, lambda k: all(agree(res[v][k], res[o][k]) for o in sib)),
            ),
        ]
        return c

    # ---------- candidates: (family, name, wins-bitset, losses-bitset, generations, picker) ----------
    # picker: ("switch", v, b) or ("vote", picked). «siempre base» goes first in every family (ties go to it).
    cands: dict[str, list] = {f: [] for f in FAMILIES}

    def add(fam: str, name: str, v: str, b: int, g: int) -> None:
        cands[fam].append((name, b & pos[v], b & neg[v], g, ("switch", v, b)))

    def add_pair(fam: str, v: str, prefix: str, n1: str, b1: int, n2: str, b2: int, g: int) -> None:
        b = b1 & b2
        if b and b not in (b1, b2):  # skip empty conjunctions and those equal to one of their conditions
            add(fam, f"{prefix}{v} si {n1} y {n2}", v, b, g)

    for fam in ("F1", "F2", "F4", "F5"):
        cands[fam].append(("siempre base", 0, 0, 1, ("switch", "r1", 0)))
    for v in VARIANTS:
        pres, every_post = pre_conditions(v), post_conditions(v)
        posts = [c for c in every_post if "hermano" not in c[0]]  # two generations: base and the variant
        sibs = [c for c in every_post if "hermano" in c[0]]  # four generations: also the two sibling variants
        add("F0", f"siempre {v}", v, full, 1)
        for name, b in pres:
            add("F1", f"{v} si {name}", v, b, 1)
        for name, b in posts:
            add("F2", f"base; {v} si {name}", v, b, 2)
        # F4: up to two conditions. Single conditions first, so a tie goes to the simpler rule.
        for name, b in pres:
            add("F4", f"{v} si {name}", v, b, 1)
        for name, b in posts:
            add("F4", f"base; {v} si {name}", v, b, 2)
        for (n1, b1), (n2, b2) in itertools.combinations(pres, 2):  # includes bands on one feature
            add_pair("F4", v, "", n1, b1, n2, b2, 1)
        for (n1, b1), (n2, b2) in itertools.combinations(posts, 2):
            add_pair("F4", v, "base; ", n1, b1, n2, b2, 2)
        for (n1, b1), (n2, b2) in itertools.product(pres, posts):
            add_pair("F4", v, "base; ", n1, b1, n2, b2, 2)
        # F5 (not in the handoff): agreement with a sibling variant, alone or with one more condition
        for name, b in sibs:
            add("F5", f"base; {v} si {name}", v, b, 4)
        for (n1, b1), (n2, b2) in itertools.product([*pres, *posts], sibs):
            add_pair("F5", v, "base; ", n1, b1, n2, b2, 4)

    # F3: vote by execution result over subsets with base; ties go to base, then to list order
    cands["F3"].append(("siempre base", 0, 0, 1, ("vote", {k: "base" for k in keys})))
    for size in range(2, len(VARIANTS) + 1):
        for sub in itertools.combinations(VARIANTS, size):
            members = ("base", *sub)
            picked = {}
            for k in keys:
                rs = [(n, res[n][k]) for n in members]
                c = Counter(r for _, r in rs if r is not None)
                if not c:
                    picked[k] = "base"
                    continue
                top = max(c.values())
                winners = {r for r, n in c.items() if n == top}
                picked[k] = next(n for n, r in rs if r in winners)
            win = bits(keys, lambda k, p=picked: runs[p[k]][k].ex == 1)
            cands["F3"].append(
                (
                    f"voto {'+'.join(members)}",
                    win & ~ex["base"] & full,
                    ex["base"] & ~win & full,
                    len(members),
                    ("vote", picked),
                )
            )

    def net(c, mask: int) -> int:
        return (c[1] & mask).bit_count() - (c[2] & mask).bit_count()

    def best(fam: str, mask: int):
        pool = cands[fam]
        i = max(range(len(pool)), key=lambda i: (net(pool[i], mask), -i))
        return pool[i]

    def folds_for(seed: int) -> list[int]:
        order = dialogues[:]
        random.Random(seed).shuffle(order)
        fold_of = {d: i % FOLDS for i, d in enumerate(order)}
        return [bits(keys, lambda k, f=f: fold_of[k[0]] == f) for f in range(FOLDS)]

    def apply(picker, k) -> int:
        if picker[0] == "switch":
            _, v, b = picker
            return runs[v][k].ex if (b >> idx[k]) & 1 else base[k].ex
        return runs[picker[1][k]][k].ex

    exb = {k: base[k].ex for k in keys}
    out: dict = {
        "runs": TUNING,
        "pliegues": FOLDS,
        "semilla": SEED,
        "candidatos_por_familia": {f: len(c) for f, c in cands.items()},
    }

    # ---------- main partition (seed 2026): pre-stated criteria ----------
    fold_bits = folds_for(SEED)
    fam_out = {}
    for fam in FAMILIES:
        chosen, per_fold = [], []
        for f in range(FOLDS):
            c = best(fam, t2 & ~fold_bits[f] & full)
            chosen.append(c)
            per_fold.append({
                "pliegue": f,
                "politica": c[0],
                "generaciones": c[3],
                "neto_entrenamiento": net(c, t2 & ~fold_bits[f] & full),
                "neto_validacion": net(c, t2 & fold_bits[f]),
            })  # fmt: skip
        fold_index = {k: next(f for f in range(FOLDS) if (fold_bits[f] >> idx[k]) & 1) for k in keys}
        held = {k: apply(chosen[fold_index[k]][4], k) for k in keys}
        ins = best(fam, t2)
        ins_ex = {k: apply(ins[4], k) for k in keys}
        names = Counter(p["politica"] for p in per_fold)
        dv = delta(exb, held, "t2")
        fam_out[fam] = {
            "descripcion": FAMILIES[fam],
            "validacion_cruzada": {"t2": dv, "t1": delta(exb, held, "t1"), "todos": delta(exb, held, "todos")},
            "por_pliegue": per_fold,
            "politica_mas_elegida": names.most_common(1)[0][0],
            "veces_elegida": names.most_common(1)[0][1],
            "mejor_en_muestra": {
                "politica": ins[0],
                "generaciones": ins[3],
                "t2": (d_ins := delta(exb, ins_ex, "t2")),
                "t1": delta(exb, ins_ex, "t1"),
                "victorias_t2": (ins[1] & t2).bit_count(),
                "perdidas_t2": (ins[2] & t2).bit_count(),
                # rough sensitivity of a gate with 1018 dialogues for this rule: 2.80 x SE scaled by sqrt(225/1018)
                "mdd_compuerta_1018_pp": round(2.80 * d_ins["se_pp"] * (len(dialogues) / 1018) ** 0.5, 2),
            },
            "B1": dv["delta_pp"] >= 2.0 and dv["ci_low_pp"] > 0,
        }
    out["familias"] = fam_out
    out["criterios"] = {"B1": {f: fam_out[f]["B1"] for f in ("F1", "F2", "F3", "F4")}, "B2": fam_out["F1"]["B1"]}

    # ---------- robustness: 20 partitions ----------
    rob = {}
    for fam in FAMILIES:
        vals = []
        for seed in SPLIT_SEEDS:
            fb = folds_for(seed)
            held_net = sum(net(best(fam, t2 & ~fb[f] & full), t2 & fb[f]) for f in range(FOLDS))
            vals.append(round(100 * held_net / n_t2, 2))
        rob[fam] = {
            "particiones": len(vals),
            "delta_t2_media": round(sum(vals) / len(vals), 2),
            "delta_t2_min": min(vals),
            "delta_t2_max": max(vals),
            "con_delta_ge_2pp": sum(x >= 2.0 for x in vals),
            "con_delta_gt_0": sum(x > 0 for x in vals),
        }
    out["robustez_particiones"] = rob

    # ---------- checks ----------
    det_out = {}
    for v in MVP["mvp4"]:
        same = [
            k for k in keys
            if not (det(v, k).get("inherit") or {}).get("applied")
            and not (det(v, k).get("inherit") or {}).get("reused")
            and (base[k].input.get("previous_predicted_sql") or []) == (runs[v][k].input.get("previous_predicted_sql") or [])
        ]  # fmt: skip
        det_out[v] = {
            "turnos": len(same),
            "mismo_sql": sum((base[k].output.sql or "") == (runs[v][k].output.sql or "") for k in same),
        }
    out["determinismo"] = det_out
    t1 = [k for k in keys if k[1] == 1]
    out["turno_1_ej1_igual_a_ej3"] = {
        "turnos": len(t1),
        "mismo_sql": sum((runs["ej1"][k].output.sql or "") == (runs["ej3"][k].output.sql or "") for k in t1),
    }
    out["filas_en_el_tope_de_100"] = {n: sum(len(runs[n][k].execution.rows or []) >= 100 for k in keys) for n in SEVEN}
    out["rasgos_sin_variacion_en_t2"] = {
        "restringido": sum(not (det("base", k).get("restricted") or {}).get("full_schema") for k in keys if k[1] >= 2),
        "sql_previo_analizable": sum(det("base", k).get("prev_parse_status") == "ok" for k in keys if k[1] >= 2),
        "turnos_t2": n_t2,
    }
    return out


def markdown(d: dict) -> str:
    iv = lambda x: f"{x['delta_pp']:+.2f} ({x['ci_low_pp']:+.2f}; {x['ci_high_pp']:+.2f})"  # noqa: E731
    L = [
        "# Políticas sin oro para recuperar las pérdidas (análisis B, versión de Claude Code)",
        "",
        "Análisis *post hoc* y exploratorio. Cada política elige, turno a turno, la salida guardada de una de las siete "
        "ejecuciones de Ag+E2 (línea base, `r1`–`r3`, `ej1`–`ej3`) con información disponible en ejecución. La regla de "
        f"cada familia se elige en cuatro pliegues de diálogos y se aplica al quinto ({d['pliegues']} pliegues, semilla "
        f"{d['semilla']}); los cinco pliegues de validación se juntan, de modo que cada turno se puntúa con una regla no "
        "elegida sobre él. Toda familia incluye «siempre base». IC del 95 % por *bootstrap* pareado por diálogo "
        "(10 000 remuestras, semilla 2026).",
        "",
        "Candidatos por familia: " + ", ".join(f"{k} {v}" for k, v in d["candidatos_por_familia"].items()) + ".",
        "",
        "| Familia | Descripción | ΔEX t ≥ 2 en validación (IC) | ΔEX t = 1 | Regla más elegida (veces de 5) | Mejor en muestra: ΔEX t ≥ 2 | B1 |",
        "|---|---|---:|---:|---|---:|---|",
    ]
    for f, x in d["familias"].items():
        L.append(
            f"| {f} | {x['descripcion']} | {iv(x['validacion_cruzada']['t2'])} | {x['validacion_cruzada']['t1']['delta_pp']:+.2f} | "
            f"{x['politica_mas_elegida']} ({x['veces_elegida']}) | {x['mejor_en_muestra']['t2']['delta_pp']:+.2f} | "
            f"{'—' if f == 'F0' else ('verdadero' if x['B1'] else 'falso') + (' (fuera del encargo)' if f == 'F5' else '')} |"
        )
    L += [
        "",
        "## Robustez: 20 particiones distintas en pliegues",
        "",
        "| Familia | ΔEX t ≥ 2 en validación: media | mínimo | máximo | Particiones con ΔEX ≥ 2 pp | Particiones con ΔEX > 0 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for f, x in d["robustez_particiones"].items():
        L.append(
            f"| {f} | {x['delta_t2_media']:+.2f} | {x['delta_t2_min']:+.2f} | {x['delta_t2_max']:+.2f} | {x['con_delta_ge_2pp']} de {x['particiones']} | {x['con_delta_gt_0']} de {x['particiones']} |"
        )
    L += [
        "",
        "## Mejor regla en muestra (optimista: elegida y puntuada en los mismos turnos)",
        "",
        "| Familia | Regla | Generaciones | ΔEX t ≥ 2 (IC) | Victorias / pérdidas t ≥ 2 | ΔEX t = 1 | Diferencia detectable con 1018 diálogos (pp, aprox.) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for f, x in d["familias"].items():
        m = x["mejor_en_muestra"]
        L.append(
            f"| {f} | {m['politica']} | {m['generaciones']} | {iv(m['t2'])} | {m['victorias_t2']} / {m['perdidas_t2']} | {m['t1']['delta_pp']:+.2f} | {m['mdd_compuerta_1018_pp']:.2f} |"
        )
    L += [
        "",
        "## Reglas elegidas por pliegue (semilla 2026)",
        "",
        "| Familia | Pliegue | Regla | Generaciones | Neto en entrenamiento | Neto en validación |",
        "|---|---:|---|---:|---:|---:|",
    ]
    for f, x in d["familias"].items():
        for p in x["por_pliegue"]:
            L.append(
                f"| {f} | {p['pliegue']} | {p['politica']} | {p['generaciones']} | {p['neto_entrenamiento']:+d} | {p['neto_validacion']:+d} |"
            )
    L += [
        "",
        "## Comprobación de determinismo",
        "",
        "Turnos de MVP-4 con el módulo inactivo y el mismo historial que la línea base (llamada nueva al modelo, temperatura 0):",
        "",
        "| Variante | Turnos | Mismo SQL |",
        "|---|---:|---:|",
    ]
    for v, x in d["determinismo"].items():
        L.append(f"| {v} | {x['turnos']} | {x['mismo_sql']} |")
    e = d["turno_1_ej1_igual_a_ej3"]
    L += [
        "",
        f"En el turno 1, `ej1` y `ej3` reciben la misma entrada: su SQL coincide en {e['mismo_sql']} de {e['turnos']} turnos. "
        "Su acuerdo en el turno 1 no es, por tanto, una señal independiente (afecta a F2, F3 y F4).",
        "",
    ]
    c = d["criterios"]
    L += [
        "## Criterios fijados de antemano",
        "",
        "B1 (ΔEX t ≥ 2 en validación ≥ 2 pp y límite inferior del IC > 0): "
        + ", ".join(f"{k} {'verdadero' if v else 'falso'}" for k, v in c["B1"].items())
        + ".",
        f"B2 (B1 con una sola generación por turno, F1): {'verdadero' if c['B2'] else 'falso'}.",
        "",
        "## Límites",
        "",
        "- Mezclar turnos de ejecuciones distintas ignora que cada una tiene su propio historial predicho.",
        "- La comparación de resultados usa las filas guardadas, que se cortan en 100: "
        + ", ".join(f"{n} {m}" for n, m in d["filas_en_el_tope_de_100"].items())
        + " turnos llegan al tope.",
        "- Los umbrales salen de los cuantiles de cada rasgo en los turnos t ≥ 2 de toda la muestra (sin oro).",
        f"- «Esquema restringido» y «SQL previo analizable» no se usan como rasgos: valen lo mismo en {d['rasgos_sin_variacion_en_t2']['restringido']} y "
        f"{d['rasgos_sin_variacion_en_t2']['sql_previo_analizable']} de los {d['rasgos_sin_variacion_en_t2']['turnos_t2']} turnos t ≥ 2.",
        "- El IC no incluye la variación debida a la elección de la regla; la tabla de robustez la muestra.",
        "- La diferencia detectable es orientativa: 2,80 × error estándar del *bootstrap*, escalado de 225 a 1018 diálogos, y supone la misma variabilidad por diálogo en CoSQL.",
        "- La compuerta de 1018 diálogos detecta unos 2,75 pp (`resultados/ejemplos/ajuste/potencia.json`).",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    data = build()
    dump("politicas.json", data)
    (OUT / "politicas.md").write_text(markdown(data))
