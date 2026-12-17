# ruff: noqa: E501  (tablas en Markdown: una fila por línea)
"""Analysis D (Claude Code's version): what the stored runs say about the add-ons planned for S5.

No model calls. Ag+E2 runs: `base` (tuning sample, SParC train) and `g_e2` (R21, CoSQL train; aggregates only).
1. Value search and the zero-row fallback, replayed on the stored agentic trace (four combinations).
2. Bounded history: where wrongly inherited elements come from, and which turns need older turns.
3. Explicit linking: composition of the table errors and recall of the restricted schema.
4. How many turns change between Ag and Ag+E2 (size of the effect of a prompt change).

Usage, from artefacto/:  python resultados/exploracion/cierre_mvp/claude/s5.py
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from comun import GATE, OUT, TUNING, delta, dump, load
from flujo import replay

from schema_agent.data.schema import get_schema
from schema_agent.data.sparc import db_path
from schema_agent.fewshot.errors import clasificar, componentes, r22_tables
from schema_agent.fewshot.values import ValueFixer
from schema_agent.harness.sql_exec import execute
from schema_agent.inherit.heritage import conditions, overinherited, r22_conditions, tables
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.scale.ratio import turn_input_tokens

SPARC = Path("../datos_externos/sparc_ampliado/n100")
COSQL = Path("../datos_externos/cosql_ampliado/n100")
PAIRS = {
    "ajuste_sparc": (TUNING["ag"], TUNING["base"], SPARC),
    "r21_cosql": (GATE["g_ag"], GATE["g_e2"], COSQL),
}  # sample: (Ag run, Ag+E2 run, data root)
POLICIES = {
    "como_esta": (False, True),
    "busqueda_de_valores": (True, True),
    "sin_respaldo_por_vacio": (False, False),
    "busqueda_de_valores_y_sin_respaldo_por_vacio": (True, False),
}  # name: (value_search, empty_fallback)


def elems(sql: str) -> set[str]:
    return {f"t:{t}" for t in tables(sql or "")} | {f"c:{c}" for c in conditions(sql or "")}


def analyse(ag_id: str, e2_id: str, root: Path) -> dict:
    ag, run = load(ag_id), load(e2_id)
    keys = sorted(run)
    assert set(ag) == set(run)
    t2 = [k for k in keys if k[1] >= 2]
    metrics = OfficialMetrics(root)
    fixers: dict[str, ValueFixer] = {}
    fcache: dict[tuple[str, str], str] = {}
    scache: dict[tuple[str, str, str], int] = {}

    def fix(db_id: str, sql: str) -> str:
        if (db_id, sql) not in fcache:
            if db_id not in fixers:
                fixers[db_id] = ValueFixer(db_path(db_id, root), get_schema(db_id, root=root))
            fcache[(db_id, sql)] = fixers[db_id].fix(sql)[0]
        return fcache[(db_id, sql)]

    def score(db_id: str, sql: str, gold: str) -> int:
        if (db_id, sql, gold) not in scache:
            scache[(db_id, sql, gold)] = int(metrics.score_turn(db_id, sql, gold).ex) if sql.strip() else 0
        return scache[(db_id, sql, gold)]

    ex0 = {k: int(run[k].ex) for k in keys}
    out: dict = {"ag": ag_id, "ag_e2": e2_id, "turnos": len(keys), "turnos_t2": len(t2)}

    # ---------- 1. value search and zero-row fallback ----------
    esc = [k for k in keys if (run[k].output.details.get("agentic") or {}).get("escalated")]
    trig = Counter(run[k].output.details["agentic"]["escalated"]["trigger"] for k in esc)
    empty_esc = [k for k in esc if run[k].output.details["agentic"]["escalated"]["trigger"] == "empty"]
    gold_empty = {
        k: (lambda e: e.ok and not e.rows)(execute(db_path(run[k].db_id, root), run[k].gold_sql)) for k in empty_esc
    }
    first_sql = {k: run[k].output.details["agentic"]["escalated"]["first"].get("sql") or "" for k in empty_esc}
    first_ex = {k: score(run[k].db_id, first_sql[k], run[k].gold_sql) for k in empty_esc}
    out["respaldo"] = {
        "turnos_escalados": len(esc),
        "pct_turnos": round(100 * len(esc) / len(keys), 2),
        "por_disparo": dict(sorted(trig.items())),
        "ex_final_en_escalados_pct": round(100 * sum(ex0[k] for k in esc) / len(esc), 2),
        "por_vacio": {
            "turnos": len(empty_esc),
            "referencia_tambien_vacia": sum(gold_empty.values()),
            "primer_sql_correcto": sum(first_ex.values()),
            "final_correcto": sum(ex0[k] for k in empty_esc),
            "final_igual_al_primer_sql": sum((run[k].output.sql or "") == first_sql[k] for k in empty_esc),
            "el_respaldo_arregla": sum(first_ex[k] == 0 and ex0[k] == 1 for k in empty_esc),
            "el_respaldo_rompe": sum(first_ex[k] == 1 and ex0[k] == 0 for k in empty_esc),
        },
    }
    calls0 = sum(len(run[k].output.llm_calls) for k in keys)
    tokens0 = sum(turn_input_tokens(run[k]) for k in keys)
    pol: dict = {}
    for name, (vs, fb) in POLICIES.items():
        ex1, paths, calls, tokens = dict(ex0), Counter(), 0, 0
        for k in keys:
            rec = run[k]
            sql, label, kept = replay(
                rec,
                lambda s, rec=rec: fix(rec.db_id, s),
                lambda s, rec=rec: execute(db_path(rec.db_id, root), s),
                vs,
                fb,
            )
            paths[label] += 1
            calls += kept
            tokens += sum(c.input_tokens for c in rec.output.llm_calls[:kept])
            if sql != (rec.output.sql or ""):
                ex1[k] = score(rec.db_id, sql, rec.gold_sql)
        if name == "como_esta":
            assert ex1 == ex0 and calls == calls0, "la repetición de la traza no reproduce la ejecución guardada"
        pol[name] = {
            "delta_ex": {s: delta(ex0, ex1, s) for s in ("t2", "t1", "todos")},
            "victorias": sum((ex0[k], ex1[k]) == (0, 1) for k in keys),
            "perdidas": sum((ex0[k], ex1[k]) == (1, 0) for k in keys),
            "caminos": dict(sorted(paths.items())),
            "llamadas_por_turno": round(calls / len(keys), 3),
            "tokens_entrada_por_turno": round(tokens / len(keys), 1),
            "tokens_entrada_frente_a_como_esta_pct": round(100 * (tokens / tokens0 - 1), 2) if tokens0 else None,
        }
    out["politicas"] = pol
    out["tokens_entrada_registrados_por_turno"] = round(tokens0 / len(keys), 1)

    # ---------- 2. bounded history ----------
    t3 = [k for k in keys if k[1] >= 3]
    src = Counter()
    for k in t3:
        rec = run[k]
        if rec.ex == 1:
            continue
        prev = rec.input.get("previous_predicted_sql") or []
        if len(prev) < 2:
            continue
        spurious = elems(rec.output.sql) - elems(rec.gold_sql)
        last, older = elems(prev[-1]), set().union(*(elems(p) for p in prev[:-1]))
        if spurious & last:
            src["del_ultimo_turno"] += 1
        elif spurious & older:
            src["solo_de_turnos_anteriores_al_ultimo"] += 1
    need_older = []
    for k in t3:
        gold_prev = [run[(k[0], t)].gold_sql for t in range(1, k[1]) if (k[0], t) in run]
        if len(gold_prev) < 2:
            continue
        keep = r22_conditions(run[k].gold_sql)
        older = set().union(*(r22_conditions(g) for g in gold_prev[:-1]))
        if (keep & older) - r22_conditions(gold_prev[-1]):
            need_older.append(k)
    out["historial"] = {
        "turnos_t3": len(t3),
        "errores_t3": sum(run[k].ex == 0 for k in t3),
        "errores_con_herencia_sobrante_t2": sum(overinherited(run[k]) for k in t2),
        "errores_t3_con_elemento_sobrante": dict(sorted(src.items())),
        "cota_historial_de_un_turno_pp": round(100 * src["solo_de_turnos_anteriores_al_ultimo"] / len(t2), 2),
        "turnos_que_necesitan_un_turno_anterior_al_ultimo": len(need_older),
        "de_ellos_correctos": sum(run[k].ex for k in need_older),
        "riesgo_historial_de_un_turno_pp": round(100 * sum(run[k].ex for k in need_older) / len(t2), 2),
    }

    # ---------- 3. explicit linking ----------
    cat = Counter()
    miss = Counter()
    for k in t2:
        rec = run[k]
        if rec.ex == 1:
            continue
        principal, _, outside = clasificar(rec, True)
        cat[principal] += 1
        if principal == "tabla_faltante":
            miss["fuera_del_subesquema" if outside else "visible_y_no_usada"] += 1
    restricted = [k for k in t2 if not (run[k].output.details.get("restricted") or {}).get("full_schema")]

    def gold_tables(sql: str) -> set[str]:
        c = componentes(sql)
        return c["tablas"] if c is not None else r22_tables(sql)

    covered = sum(
        gold_tables(run[k].gold_sql) <= {t.lower() for t in (run[k].output.details["restricted"].get("tables") or {})}
        for k in restricted
    )
    link = cat["tabla_faltante"] + cat["tabla_extra"] + cat["distraccion"]
    out["vinculacion"] = {
        "errores_t2": sum(cat.values()),
        "tabla_faltante": cat["tabla_faltante"],
        "tabla_faltante_detalle": dict(sorted(miss.items())),
        "tabla_extra": cat["tabla_extra"],
        "distraccion": cat["distraccion"],
        "cota_pp": round(100 * link / len(t2), 2),
        "turnos_t2_con_subesquema": len(restricted),
        "subesquema_contiene_las_tablas_de_referencia": covered,
        "recuerdo_del_subesquema_pct": round(100 * covered / len(restricted), 2) if restricted else None,
    }

    # ---------- 4. turns that change between Ag and Ag+E2 ----------
    w = sum(ag[k].ex == 0 and run[k].ex == 1 for k in t2)
    lo = sum(ag[k].ex == 1 and run[k].ex == 0 for k in t2)
    out["cambio_de_entrada_ag_a_ag_e2"] = {
        "victorias_t2": w,
        "perdidas_t2": lo,
        "turnos_con_sql_distinto_pct": round(
            100 * sum((ag[k].output.sql or "") != (run[k].output.sql or "") for k in t2) / len(t2), 2
        ),
        "turnos_que_cambian_de_resultado_pct": round(100 * (w + lo) / len(t2), 2),
        "delta_ex": delta({k: int(ag[k].ex) for k in keys}, ex0, "t2"),
    }
    return out


def markdown(d: dict) -> str:
    iv = lambda x: f"{x['delta_pp']:+.2f} ({x['ci_low_pp']:+.2f}; {x['ci_high_pp']:+.2f})"  # noqa: E731
    S = d["muestras"]
    L = [
        "# Evidencia fuera de línea sobre los complementos previstos para S5 (análisis D, versión de Claude Code)",
        "",
        "Análisis *post hoc* y exploratorio, sin llamadas al modelo, sobre las ejecuciones de Ag+E2 de la muestra de ajuste "
        "(SParC *train*, 780 turnos) y de R21 (CoSQL *train*, 3087 turnos; solo agregados). IC del 95 % por *bootstrap* pareado por diálogo.",
        "",
        "## 1. Búsqueda de valores y respaldo por cero filas",
        "",
        "El respaldo de Ag+E2 descarta el primer intento sobre el subesquema cuando falla o devuelve cero filas, y responde con el esquema completo.",
        "",
        "| Muestra | Turnos escalados | Por vacío / por error | Por vacío: la referencia también es vacía | Por vacío: primer SQL ya correcto | Por vacío: el respaldo arregla / rompe | Por vacío: el final es el mismo SQL |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for n, x in S.items():
        r, v = x["respaldo"], x["respaldo"]["por_vacio"]
        L.append(
            f"| {n} | {r['turnos_escalados']} ({r['pct_turnos']} %) | {r['por_disparo'].get('empty', 0)} / {r['por_disparo'].get('error', 0)} | {v['referencia_tambien_vacia']} | "
            f"{v['primer_sql_correcto']} | {v['el_respaldo_arregla']} / {v['el_respaldo_rompe']} | {v['final_igual_al_primer_sql']} |"
        )
    L += [
        "",
        "**Repetición de la traza guardada con cada combinación.**",
        "",
        "| Muestra | Política | ΔEX t ≥ 2 (IC) | ΔEX todos (IC) | Victorias / pérdidas | Llamadas por turno | Tokens de entrada frente a «como está» |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for n, x in S.items():
        for p, y in x["politicas"].items():
            L.append(
                f"| {n} | {p} | {iv(y['delta_ex']['t2'])} | {iv(y['delta_ex']['todos'])} | {y['victorias']} / {y['perdidas']} | {y['llamadas_por_turno']} | {y['tokens_entrada_frente_a_como_esta_pct']:+.2f} % |"
            )
    L += [
        "",
        "## 2. Historial acotado",
        "",
        "Errores en t ≥ 3 con un elemento sobrante (tabla o condición que la referencia no tiene) según de dónde viene: del SQL predicho del último turno "
        "o solo de turnos anteriores. Solo los segundos los quitaría un historial de un turno. El riesgo son los turnos cuya referencia conserva una "
        "condición de un turno anterior al último que el último no tiene.",
        "",
        "| Muestra | Errores t ≥ 3 | Sobrante del último turno | Sobrante solo de turnos anteriores | Cota de un historial de un turno (pp de t ≥ 2) | Turnos que necesitan un turno anterior al último | De ellos, correctos hoy | Riesgo (pp de t ≥ 2) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for n, x in S.items():
        h = x["historial"]
        e = h["errores_t3_con_elemento_sobrante"]
        L.append(
            f"| {n} | {h['errores_t3']} | {e.get('del_ultimo_turno', 0)} | {e.get('solo_de_turnos_anteriores_al_ultimo', 0)} | {h['cota_historial_de_un_turno_pp']} | "
            f"{h['turnos_que_necesitan_un_turno_anterior_al_ultimo']} | {h['de_ellos_correctos']} | {h['riesgo_historial_de_un_turno_pp']} |"
        )
    L += [
        "",
        "## 3. Vinculación explícita",
        "",
        "| Muestra | Errores t ≥ 2 | Tabla faltante (visible y no usada / fuera del subesquema) | Tabla sobrante | Tabla de distracción | Cota (pp de t ≥ 2) | Recuerdo del subesquema |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for n, x in S.items():
        v = x["vinculacion"]
        m = v["tabla_faltante_detalle"]
        L.append(
            f"| {n} | {v['errores_t2']} | {v['tabla_faltante']} ({m.get('visible_y_no_usada', 0)} / {m.get('fuera_del_subesquema', 0)}) | {v['tabla_extra']} | {v['distraccion']} | {v['cota_pp']} | "
            f"{v['subesquema_contiene_las_tablas_de_referencia']} de {v['turnos_t2_con_subesquema']} ({v['recuerdo_del_subesquema_pct']} %) |"
        )
    L += [
        "",
        "## 4. Turnos que cambian al cambiar la entrada (de Ag a Ag+E2, t ≥ 2)",
        "",
        "| Muestra | SQL distinto | Victorias | Pérdidas | Cambian de resultado | ΔEX (IC) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for n, x in S.items():
        c = x["cambio_de_entrada_ag_a_ag_e2"]
        L.append(
            f"| {n} | {c['turnos_con_sql_distinto_pct']} % | {c['victorias_t2']} | {c['perdidas_t2']} | "
            f"{c['turnos_que_cambian_de_resultado_pct']} % | {iv(c['delta_ex'])} |"
        )
    L += [
        "",
        "## Límites",
        "",
        "- La repetición de la traza conserva el historial de la ejecución original: un SQL distinto no se propaga a los turnos siguientes.",
        "- Las cotas y el riesgo del historial y de la vinculación salen de reglas sobre el SQL; son cotas, no efectos medidos.",
        "- El historial acotado y la vinculación explícita cambian la entrada del modelo y no se pueden simular sin llamadas.",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    data = {"muestras": {name: analyse(*args) for name, args in PAIRS.items()}}
    dump("s5.json", data)
    (OUT / "s5.md").write_text(markdown(data))
