# ruff: noqa  — análisis posterior de R21 (sin veredicto): herencia de contexto sobrante y turnos con referencia
"""Uso: python sobreherencia.py  (desde artefacto/). Lee las dos ejecuciones de R21 y escribe sobreherencia.json.

Sobre los turnos t ≥ 2:
- «Error con herencia sobrante»: EX = 0 y el SQL producido contiene una tabla o una condición del WHERE del SQL
  producido en el turno anterior que no está en la referencia (heurística por expresiones regulares).
- «Con referencia»: la pregunta contiene una expresión que remite a turnos anteriores (these, them, also, …).
- «La referencia arrastra»: el SQL de referencia comparte una condición, o todas las tablas (si eran > 1), con la
  referencia del turno anterior.
Solo agregados: sin preguntas ni SQL (los datos de CoSQL no se redistribuyen)."""
import json
import re
from collections import Counter
from pathlib import Path

RUNS = Path("runs")
A_ID, B_ID = "20261204-141158_A-min_train_s2026", "20261206-173146_A-min-estado-col_train_s2026"
OUT = Path(__file__).with_name("sobreherencia.json")
CUE = re.compile(r"\b(these|those|them|their|they|its|it|that|this|also|same|such|ones|each of|of them|among|above|"
                 r"previous|mentioned|listed|he|she|his|her)\b", re.I)


def load(run_id):
    return {(r["dialogue_index"], r["turn"]): r for r in map(json.loads, open(RUNS / run_id / "turns.jsonl"))}


def tables(sql):
    return {t.lower() for t in re.findall(r"(?:from|join)\s+([A-Za-z_]\w*)", sql, re.I)}


def conditions(sql):
    m = re.search(r"\bwhere\b(.*?)(group by|order by|limit|$)", sql, re.I | re.S)
    if not m:
        return set()
    parts = re.split(r"\band\b|\bor\b", m.group(1), flags=re.I)
    return {re.sub(r"[\s\"']", "", re.sub(r"\bt\d\.", "", c.lower())) for c in parts if c.strip()}


def inherited(r):
    prev = r["input"]["previous_predicted_sql"]
    if not prev:
        return False
    p, s, g = prev[-1], r["output"]["sql"], r["gold_sql"]
    return bool(((tables(s) - tables(g)) & tables(p)) or ((conditions(s) - conditions(g)) & conditions(p)))


A, B = load(A_ID), load(B_ID)
c = Counter()
for k, b in B.items():
    if k[1] < 2:
        continue
    a = A[k]
    for tag, r in (("A", a), ("B", b)):
        if r["ex"] == 0:
            c[f"{tag}_errores"] += 1
            c[f"{tag}_errores_herencia"] += inherited(r)
    if a["ex"] == 1 and b["ex"] == 0:
        c["perdidos"] += 1
        c["perdidos_B_herencia"] += inherited(b)
    if a["ex"] == 0 and b["ex"] == 1:
        c["ganados"] += 1
        c["ganados_A_herencia"] += inherited(a)
    g, pg = b["gold_sql"], A[(k[0], k[1] - 1)]["gold_sql"]
    carries = bool(conditions(g) & conditions(pg)) or (len(tables(pg)) > 1 and tables(pg) <= tables(g))
    key = "con_referencia" if CUE.search(b["input"]["question"]) else "sin_referencia"
    c[f"{key}_turnos"] += 1
    c[f"{key}_arrastra"] += carries
    c[f"{key}_ex_A"] += a["ex"]
    c[f"{key}_ex_B"] += b["ex"]

pct = lambda x, n: round(100 * x / n, 2)
out = {"posthoc": True, "runs": {"A": A_ID, "B": B_ID}, "turnos_t2": c["con_referencia_turnos"] + c["sin_referencia_turnos"]}
out["herencia_sobrante"] = {
    t: {"errores": c[f"{t}_errores"], "con_herencia": c[f"{t}_errores_herencia"],
        "pct": pct(c[f"{t}_errores_herencia"], c[f"{t}_errores"])} for t in ("A", "B")}
out["perdidos_ganados"] = {"perdidos": c["perdidos"], "perdidos_B_herencia": c["perdidos_B_herencia"],
                           "ganados": c["ganados"], "ganados_A_herencia": c["ganados_A_herencia"]}
out["por_referencia"] = {
    key: {"turnos": c[f"{key}_turnos"], "ex_A": c[f"{key}_ex_A"], "ex_B": c[f"{key}_ex_B"],
          "ex_A_pct": pct(c[f"{key}_ex_A"], c[f"{key}_turnos"]), "ex_B_pct": pct(c[f"{key}_ex_B"], c[f"{key}_turnos"]),
          "dif_pp": round(pct(c[f"{key}_ex_B"], c[f"{key}_turnos"]) - pct(c[f"{key}_ex_A"], c[f"{key}_turnos"]), 2),
          "referencia_arrastra_pct": pct(c[f"{key}_arrastra"], c[f"{key}_turnos"])}
    for key in ("con_referencia", "sin_referencia")}
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(out, ensure_ascii=False, indent=2))
