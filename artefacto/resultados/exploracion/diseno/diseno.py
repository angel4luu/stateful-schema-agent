# ruff: noqa  — análisis de diseño previo al agente completo (sin veredicto; 0 USD, ejecuciones existentes, sin dev)
"""Uso: uv run python resultados/exploracion/diseno/diseno.py  (desde artefacto/). Escribe diseno.json y diseno.md.

Reúne tres fuentes para decidir qué componentes se prueban en una iteración nueva del producto mínimo, cuáles entran
en el agente completo (S5) con una comprobación de no perjuicio y cuáles se descartan:

A. Evidencia de la revisión: lectura y mediana del efecto de la clase de cada componente (latex/slr/numeros.tex).
B. Errores de la mejor configuración (Ag+E2, gate R21, CoSQL train con ≈ 100 tablas; categorías de fallos.py) y cotas
   superiores de lo que cada candidato podría corregir:
   - reinicio por cambio de tema (P1): errores de herencia en turnos cuya referencia no comparte tablas con la del
     turno anterior;
   - búsqueda de valores: errores en los que la consulta coincide con la referencia salvo en los literales;
   - herencia omitida (edición del SQL previo): la referencia conserva una condición de la referencia anterior y la
     predicción no la tiene;
   - el resto, por la categoría principal que atiende cada candidato.
   Las cotas no se suman: un error puede entrar en varias.
   La cota es la proporción de turnos t ≥ 2 en esos errores: el máximo de EX que el componente podría recuperar si los
   corrigiera todos sin romper otros.
C. Comportamiento conjunto: EX por grupo de turnos, respaldo, recuerdo del subesquema, tokens por turno y turnos con
   y sin referencia a turnos anteriores, en el esquema ampliado (R21: Ag y Ag+E2) y en el original (S3, SParC train:
   Ag y Ag+E1; Ag+E2 no se ejecutó con el esquema original).
D. Asignación propuesta (la decide la autora), con el criterio de refinamiento de la tesis:
   - clase de lectura «consenso» en la revisión → S5 con comprobación de no perjuicio;
   - si no, cota ≥ COTA_MIN pp (el margen de H1) → iteración del producto mínimo con su compuerta;
   - si no → fuera del agente (efecto posible menor que el margen de decisión).
Solo agregados: sin preguntas ni SQL.
"""
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import sqlglot
from sqlglot import exp

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("fallos", AQUI.parent / "fallos" / "fallos.py")
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)

NUMEROS = AQUI.parents[3] / "latex" / "slr" / "numeros.tex"
R21 = {"Ag": F.A_ID, "Ag+E2": F.B_ID}
S3 = {"Ag": "20261202-105516_A-min_train_s2026", "Ag+E1": "20261202-111324_A-min-estado_train_s2026"}
# Expresiones que remiten a turnos anteriores: la misma lista que R22 (r21/sobreherencia.py)
CUE = re.compile(r"\b(these|those|them|their|they|its|it|that|this|also|same|such|ones|each of|of them|among|above|"
                 r"previous|mentioned|listed|he|she|his|her)\b", re.I)
COTA_MIN = 2.0  # pp: el margen de no inferioridad de H1

# Candidatos: clase de la revisión (prefijo de las macros \gan…), estado en Ag+E2 y categoría de error que atiende
CANDIDATOS = [
    ("tema", "Análisis del discurso: reinicio por cambio de tema", "MtPIunoAnalisisDiscurso", "ausente", "p1"),
    ("restricciones", "Análisis del discurso: qué restricciones heredadas siguen", "MtPIunoAnalisisDiscurso",
     "ausente", "herencia"),
    ("valores", "Herramienta de búsqueda de valores", "MtPItresEnriquecimientoEsquema", "ausente", "valores"),
    ("vinculacion", "Vinculación explícita por el modelo", "MtPItresVinculacionEsquemas", "parcial", "vinculacion"),
    ("edicion", "Edición explícita del SQL previo", "MtPIdosSqlResultados", "parcial", "herencia_omitida"),
    ("historial", "Historial acotado", "MtPIdosGestionHistorial", "ausente", "largos"),
    ("correccion", "Corrección del primer intento", "MtPIcuatroAutocorreccionRetroalimentacion", "parcial", "error"),
    ("razonamiento", "Razonamiento guiado", "MtPItresDecodificacionRazonamiento", "ausente", "agrupacion_orden"),
    ("ejemplos", "Ejemplos en la entrada", None, "ausente", "seleccion"),
]


def slr():
    vals = dict(re.findall(r"\\newcommand\{\\(gan\w+)\}\{(?:\\num\{)?([^}\\]+)", NUMEROS.read_text(encoding="utf-8")))
    return vals


def tokens(r):
    return sum(c["input_tokens"] for c in r["output"]["llm_calls"])


def gold_tables(r):
    c = F.componentes(r["gold_sql"])
    return c["tablas"] if c else F.r22_tables(r["gold_sql"])


def enmascarar(sql):
    """Estructura con los literales sustituidos (en minúsculas) y la lista de literales (con su caja): dos consultas
    que solo difieren en valores tienen la misma estructura y distintos literales. Las cadenas entre comillas dobles
    (estilo de Spider) se leen como literales."""
    sql = re.sub(r'"([^"]*)"', lambda m: "'" + m.group(1).replace("'", "''") + "'", sql)
    try:
        t = sqlglot.parse_one(sql, read="sqlite")
    except Exception:
        return None
    for c in t.find_all(exp.Column):
        c.set("table", None)
    for a in list(t.find_all(exp.TableAlias)):
        a.pop()
    lits = sorted(l.this for l in t.find_all(exp.Literal))
    for l in list(t.find_all(exp.Literal)):
        l.replace(exp.Literal.string("?"))
    return t.sql().lower(), lits


def pct(a, b):
    return round(100 * a / b, 2) if b else None


def comportamiento(runs, ref):
    """EX por grupo de turnos, tokens, respaldo, recuerdo del subesquema y turnos con referencia, por configuración."""
    out = {}
    for cfg, rr in runs.items():
        g = defaultdict(lambda: [0, 0])
        cue = defaultdict(lambda: [0, 0])
        tema = defaultdict(lambda: [0, 0])
        esc = Counter()
        rec = Counter()
        tok = []
        for k, r in rr.items():
            g[r["turn_group"]][0] += r["ex"]
            g[r["turn_group"]][1] += 1
            tok.append(tokens(r))
            if k[1] >= 2:
                c = "con_referencia" if CUE.search(r["input"]["question"]) else "sin_referencia"
                cue[c][0] += r["ex"]
                cue[c][1] += 1
                prev = ref.get((k[0], k[1] - 1))
                if prev is not None:
                    t = "cambio_de_tema" if not (gold_tables(r) & gold_tables(prev)) else "continuacion"
                    tema[t][0] += r["ex"]
                    tema[t][1] += 1
            ag = r["output"]["details"].get("agentic") or {}
            if "escalated" in ag:
                esc["turnos"] += 1
                esc["ex"] += r["ex"]
                esc[ag["escalated"]["trigger"]] += 1
            sub = r["output"]["details"].get("restricted")
            if sub and not sub.get("full_schema") and k[1] >= 2:
                rec["turnos"] += 1
                rec["completo"] += gold_tables(r) <= {t.lower() for t in sub.get("tables") or {}}
        n = len(rr)
        d = {
            "turnos": n,
            "ex_por_grupo": {k: {"pct": pct(*v), "n": v[1]} for k, v in sorted(g.items())},
            "tokens_por_turno": round(sum(tok) / n, 1),
            "ex_t2_por_referencia": {k: {"pct": pct(*v), "n": v[1]} for k, v in cue.items()},
            "ex_t2_por_tema": {k: {"pct": pct(*v), "n": v[1]} for k, v in tema.items()},
        }
        if esc:
            d["respaldo"] = {"turnos": esc["turnos"], "pct_turnos": pct(esc["turnos"], n),
                             "ex_pct": pct(esc["ex"], esc["turnos"]),
                             "disparo": {k: v for k, v in esc.items() if k not in ("turnos", "ex")}}
        if rec:
            d["recuerdo_subesquema_t2"] = {"turnos": rec["turnos"], "pct": pct(rec["completo"], rec["turnos"])}
        out[cfg] = d
    return out


def cotas(B):
    """Cotas superiores sobre los turnos t ≥ 2 de Ag+E2 (R21)."""
    t2 = {k: r for k, r in B.items() if k[1] >= 2}
    n = len(t2)
    c = Counter()
    for k, r in t2.items():
        if r["ex"] == 1:
            continue
        principal, multi, _ = F.clasificar(r, True)
        c[principal] += 1
        if principal == "herencia":
            prev = B.get((k[0], k[1] - 1))
            if prev is not None and not (gold_tables(r) & gold_tables(prev)):
                c["p1"] += 1
        if principal in ("tabla_faltante", "tabla_extra", "distraccion"):
            c["vinculacion"] += 1
        if r["execution"]["ok"]:
            p, g = enmascarar(r["output"]["sql"]), enmascarar(r["gold_sql"])
            if p and g and p[0] == g[0] and p[1] != g[1]:
                c["valores"] += 1
                c["valores_mayusculas"] += [x.lower() for x in p[1]] == [x.lower() for x in g[1]]
        prev = B.get((k[0], k[1] - 1))
        if prev is not None:  # herencia omitida: la referencia conserva una condición de la referencia anterior
            keep = F.r22_conditions(r["gold_sql"]) & F.r22_conditions(prev["gold_sql"])
            c["herencia_omitida"] += bool(keep - F.r22_conditions(r["output"]["sql"] or ""))
        if r["turn"] >= 4:
            c["largos"] += principal == "herencia"
    return {"turnos_t2": n, "errores_t2": sum(c[k] for k in F.ORDEN),
            "cota_pp": {k: pct(v, n) for k, v in c.items()}, "n": dict(c)}


def asignar(slr_vals, cot):
    filas = []
    for clave, nombre, clase, estado, objetivo in CANDIDATOS:
        lect = slr_vals.get(f"gan{clase}Lect") if clase else None
        med = slr_vals.get(f"gan{clase}Med") if clase else None
        n = slr_vals.get(f"gan{clase}N") if clase else None
        cota = cot["cota_pp"].get(objetivo, 0.0) or 0.0
        if lect == "consenso":
            dest = "S5 (comprobación de no perjuicio)"
        elif cota >= COTA_MIN:
            dest = "iteración del producto mínimo"
        else:
            dest = "fuera (cota menor que el margen)"
        filas.append({"clave": clave, "componente": nombre, "clase_slr": clase, "lectura": lect, "mediana_pp": med,
                      "estudios": n, "estado_ag_e2": estado, "objetivo": objetivo, "cota_pp": cota, "destino": dest})
    return filas


def main():
    vals = slr()
    B = F.load(R21["Ag+E2"])
    runs21 = {c: F.load(r) for c, r in R21.items()}
    runs3 = {c: F.load(r) for c, r in S3.items()}
    ref21, ref3 = runs21["Ag"], runs3["Ag"]  # la referencia es la misma en ambas configuraciones
    cot = cotas(B)
    res = {
        "posthoc": True,
        "etiqueta": "análisis de diseño previo al agente completo (sin veredicto)",
        "runs": {"R21_cosql_n100": R21, "S3_sparc_original": S3},
        "cota_min_pp": COTA_MIN,
        "cotas_ag_e2_r21": cot,
        "comportamiento": {"R21_cosql_n100": comportamiento(runs21, ref21),
                           "S3_sparc_original": comportamiento(runs3, ref3)},
        "asignacion": asignar(vals, cot),
    }
    (AQUI / "diseno.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    md = ["<!-- Generado por diseno.py; no editar. -->", "# Análisis de diseño previo al agente completo", "",
          f"Cotas sobre los {cot['turnos_t2']} turnos t ≥ 2 de Ag+E2 (R21); asignación con el criterio de refinamiento "
          f"(consenso → S5; cota ≥ {COTA_MIN} pp → iteración; si no, fuera).", "",
          "| Componente | Lectura (revisión) | Mediana (pp) | Estudios | En Ag+E2 | Cota (pp) | Destino propuesto |",
          "|---|---|---:|---:|---|---:|---|"]
    for f in res["asignacion"]:
        md.append(f"| {f['componente']} | {f['lectura'] or '—'} | {f['mediana_pp'] or '—'} | {f['estudios'] or '—'} | "
                  f"{f['estado_ag_e2']} | {f['cota_pp']} | {f['destino']} |")
    md += ["", "## Comportamiento", ""]
    for dato, d in res["comportamiento"].items():
        for cfg, v in d.items():
            md.append(f"- {dato} · {cfg}: tokens/turno {v['tokens_por_turno']}; EX por grupo "
                      + ", ".join(f"{g} {x['pct']} (n {x['n']})" for g, x in v["ex_por_grupo"].items())
                      + "; EX t≥2 por tema " + ", ".join(f"{g} {x['pct']} (n {x['n']})" for g, x in v["ex_t2_por_tema"].items())
                      + "; por referencia " + ", ".join(f"{g} {x['pct']}" for g, x in v["ex_t2_por_referencia"].items())
                      + (f"; respaldo {v['respaldo']}" if "respaldo" in v else "")
                      + (f"; recuerdo del subesquema t≥2 {v['recuerdo_subesquema_t2']}" if "recuerdo_subesquema_t2" in v else ""))
    (AQUI / "diseno.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
