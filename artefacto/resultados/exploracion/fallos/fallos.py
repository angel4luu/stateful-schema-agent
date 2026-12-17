# ruff: noqa  — análisis posterior de los fallos de Ag+E2 (sin veredicto), entrada del diseño del agente completo (S5)
"""Uso: uv run python resultados/exploracion/fallos/fallos.py  (desde artefacto/). Escribe fallos.json.

Lee las dos ejecuciones del gate R21 (CoSQL train, ≈ 100 tablas por base): Ag (A-min) y Ag+E2 (A-min-estado-col), y
clasifica cada turno con EX = 0 en una categoría principal, por este orden de prioridad (heurística, con sqlglot):

1. error: sin SQL, o el SQL no se ejecuta.
2. distraccion: usa una tabla de distracción (las añadidas llevan el prefijo «base__»).
3. herencia: conserva una tabla o una condición del WHERE del SQL predicho en el turno anterior que la referencia no
   tiene (la misma regla que R22, sobreherencia.py; solo t ≥ 2).
4. tabla_faltante: falta una tabla de la referencia. En Ag+E2 se separa si la tabla quedó fuera del subesquema del
   primer intento y el turno no pasó al respaldo («fuera_subesquema»).
5. tabla_extra: sobra una tabla (que no es de distracción ni heredada).
6. seleccion: mismas tablas; difieren las expresiones del SELECT (columnas sin calificador). Se desglosa por la forma
   de la respuesta: asterisco, añade u omite columnas, conteo o DISTINCT, otras columnas.
7. condicion: mismo SELECT; difieren las condiciones del WHERE (operadores o valores).
8. agrupacion_orden: difieren GROUP BY, HAVING, ORDER BY o LIMIT.
9. otros: los componentes normalizados coinciden o la consulta no es un SELECT simple (UNION, subconsultas en la
   cabeza, …): DISTINCT, condiciones del JOIN, formato de valores o referencias discutibles.

Además, una etiqueta múltiple (sin prioridad) cuenta cada componente que difiere. Solo agregados: sin preguntas ni
SQL (los datos de CoSQL no se redistribuyen). Cada categoría se asocia a las clases de la revisión no adoptadas o
parciales que podrían atenderla (CANDIDATOS); la asociación es una hipótesis de diseño, no un resultado.
"""
import json
import re
from collections import Counter
from pathlib import Path

import sqlglot
from sqlglot import exp

RUNS = Path("runs")
A_ID, B_ID = "20261204-141158_A-min_train_s2026", "20261206-173146_A-min-estado-col_train_s2026"
OUT = Path(__file__).with_name("fallos.json")
ORDEN = ["error", "distraccion", "herencia", "tabla_faltante", "tabla_extra", "seleccion", "condicion",
         "agrupacion_orden", "otros"]
CANDIDATOS = {
    "error": "corrección del primer intento (hoy solo en el respaldo)",
    "distraccion": "vinculación explícita por el modelo; recuperación por embeddings (PI3)",
    "herencia": "análisis del discurso y la correferencia: decidir si el turno continúa o cambia de tema (PI1)",
    "tabla_faltante": "vinculación explícita; inferencia de joins por el grafo de claves foráneas (PI3)",
    "tabla_extra": "vinculación explícita; edición del SQL previo (PI2, PI3)",
    "seleccion": "ejemplos en la entrada; edición del SQL previo (PI2)",
    "condicion": "herramientas de búsqueda de valores; enriquecimiento con el contenido (PI3)",
    "agrupacion_orden": "ejemplos en la entrada; razonamiento guiado (PI3)",
    "otros": "revisión manual (formato de valores, referencias discutibles)",
}


def load(run_id):
    return {(r["dialogue_index"], r["turn"]): r for r in map(json.loads, open(RUNS / run_id / "turns.jsonl"))}


# --- regla de herencia de R22 (sobreherencia.py), copiada para que las cifras coincidan ---
def r22_tables(sql):
    return {t.lower() for t in re.findall(r"(?:from|join)\s+([A-Za-z_]\w*)", sql, re.I)}


def r22_conditions(sql):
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
    return bool(((r22_tables(s) - r22_tables(g)) & r22_tables(p))
                or ((r22_conditions(s) - r22_conditions(g)) & r22_conditions(p)))


# --- componentes normalizados ---
def componentes(sql):
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return None
    if not isinstance(tree, exp.Select):
        return None
    for c in tree.find_all(exp.Column):  # sin calificador: las tablas se comparan aparte
        c.set("table", None)
    sel = sorted((e.this if isinstance(e, exp.Alias) else e).sql().lower() for e in tree.expressions)
    where = tree.args.get("where")
    conds = set()
    if where is not None:
        conds = {c.sql().lower() for c in where.this.flatten()} if isinstance(where.this, exp.And) else {
            where.this.sql().lower()}
    resto = tuple((tree.args.get(k).sql().lower() if tree.args.get(k) is not None else "")
                  for k in ("group", "having", "order", "limit"))
    return {"tablas": {t.name.lower() for t in tree.find_all(exp.Table)}, "select": sel, "where": conds, "resto": resto}


def clasificar(r, con_subesquema):
    sql = (r["output"]["sql"] or "").strip()
    if not sql or not r["execution"]["ok"]:
        return "error", {"error"}, None
    p, g = componentes(sql), componentes(r["gold_sql"])
    tp, tg = r22_tables(sql), r22_tables(r["gold_sql"])
    if p is not None and g is not None:
        tp, tg = p["tablas"], g["tablas"]
    multi = set()
    if any("__" in t for t in tp - tg):
        multi.add("distraccion")
    if r["turn"] >= 2 and inherited(r):
        multi.add("herencia")
    faltan = tg - tp
    if faltan:
        multi.add("tabla_faltante")
    if {t for t in tp - tg if "__" not in t}:
        multi.add("tabla_extra")
    if p is not None and g is not None and tp == tg:
        if p["select"] != g["select"]:
            multi.add("seleccion")
        if p["where"] != g["where"]:
            multi.add("condicion")
        if p["resto"] != g["resto"]:
            multi.add("agrupacion_orden")
    principal = next((c for c in ORDEN if c in multi), "otros")
    fuera = None
    if con_subesquema and principal == "tabla_faltante":
        det = r["output"]["details"]
        sub = (det.get("restricted") or {})
        escalado = "escalated" in (det.get("agentic") or {})
        if not sub.get("full_schema") and not escalado:
            fuera = bool({t for t in faltan} - {t.lower() for t in (sub.get("tables") or {})})
    return principal, multi or {"otros"}, fuera


def forma(r):
    """Subtipo de un error de selección: qué columnas devuelve la predicción frente a la referencia."""
    p, g = componentes(r["output"]["sql"]), componentes(r["gold_sql"])
    ps, gs = set(p["select"]), set(g["select"])
    if "*" in ps or "*" in gs:
        return "asterisco"
    if ps > gs:
        return "anade_columnas"
    if ps < gs:
        return "omite_columnas"
    if any("count" in x for x in ps | gs) or any("distinct" in x for x in ps | gs):
        return "conteo_o_distinct"
    return "otras_columnas"


def resumen(runs, con_subesquema):
    out = {}
    for grupo, cond in (("todos", lambda k: True), ("t2", lambda k: k[1] >= 2)):
        c, m, fuera, formas = Counter(), Counter(), Counter(), Counter()
        errores = 0
        for k, r in runs.items():
            if not cond(k) or r["ex"] == 1:
                continue
            errores += 1
            principal, multi, f = clasificar(r, con_subesquema)
            c[principal] += 1
            m.update(multi)
            if principal == "seleccion":
                formas[forma(r)] += 1
            if f is not None:
                fuera["fuera_subesquema" if f else "dentro_subesquema"] += 1
        out[grupo] = {
            "errores": errores,
            "principal": {k: {"n": c[k], "pct": round(100 * c[k] / errores, 2)} for k in ORDEN},
            "multiple": {k: {"n": m[k], "pct": round(100 * m[k] / errores, 2)} for k in ORDEN},
            "seleccion_forma": dict(formas),
            **({"tabla_faltante_subesquema": dict(fuera)} if con_subesquema else {}),
        }
    return out


def main():
    A, B = load(A_ID), load(B_ID)
    perdidos = Counter()
    for k, b in B.items():
        if A[k]["ex"] == 1 and b["ex"] == 0:
            perdidos[clasificar(b, True)[0]] += 1
    res = {
        "posthoc": True,
        "etiqueta": "análisis posterior de los fallos (sin veredicto); heurística por componentes con sqlglot",
        "runs": {"Ag": A_ID, "Ag+E2": B_ID},
        "turnos": len(B),
        "Ag": resumen(A, False),
        "Ag+E2": resumen(B, True),
        "perdidos_Ag+E2_frente_a_Ag": dict(perdidos),
        "candidatos": CANDIDATOS,
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")

    # Resumen generado (fallos.md): categorías de los errores en t ≥ 2, de mayor a menor en Ag+E2, con su candidato
    b2, a2 = res["Ag+E2"]["t2"], res["Ag"]["t2"]
    filas = sorted(ORDEN, key=lambda k: -b2["principal"][k]["n"])
    md = ["<!-- Generado por fallos.py; no editar. -->", "# Fallos de Ag+E2 en el gate R21 (CoSQL train, ≈ 100 tablas)", "",
          f"Análisis posterior, sin veredicto. Errores (EX = 0) en t ≥ 2: Ag+E2 {b2['errores']}, Ag {a2['errores']}. "
          "Categoría principal por prioridad; «múltiple» cuenta cada componente que difiere.", "",
          "| Categoría | Ag+E2 principal (%) | Ag+E2 múltiple (%) | Ag principal (%) | Candidato (hipótesis de diseño) |",
          "|---|---:|---:|---:|---|"]
    for k in filas:
        md.append(f"| {k} | {b2['principal'][k]['pct']} | {b2['multiple'][k]['pct']} | {a2['principal'][k]['pct']} | "
                  f"{CANDIDATOS[k]} |")
    fs = b2["seleccion_forma"]
    md += ["", "Errores de selección en Ag+E2 por forma de la respuesta: " +
           ", ".join(f"{k} {v}" for k, v in sorted(fs.items(), key=lambda x: -x[1])) + ".",
           f"Tablas faltantes en Ag+E2 sin respaldo: {b2.get('tabla_faltante_subesquema', {})}.",
           "Turnos que Ag acierta y Ag+E2 falla, por categoría: " +
           ", ".join(f"{k} {v}" for k, v in sorted(res["perdidos_Ag+E2_frente_a_Ag"].items(), key=lambda x: -x[1])) + ".",
           "", "Límites: la regla de herencia (R22) no ve las condiciones heredadas dentro de subconsultas, así que la herencia"
           " es una cota inferior; los errores de valor (mayúsculas, erratas) caen en «condicion» u «otros»."]
    OUT.with_suffix(".md").write_text("\n".join(md) + "\n")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
