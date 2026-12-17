"""EHR-SeqSQL (005, US4, T042–T043): resumen agregado y exploratorio de Ag (A-min) y Ag+E2 (A-min-estado-col), sin
veredicto.

El analizador oficial de test-suite-sql-eval no lee buena parte del SQL de EHR-SeqSQL (funciones de ventana,
`datetime(...)`): con la referencia como predicción da 40 % de EX por el camino habitual. Por eso EX se recalcula aquí
con `OfficialMetrics.score_ex`, el mismo `eval_exec_match` oficial sin analizar la referencia (la referencia contra sí
misma: 100 % en los turnos de la muestra); QM e IM no se informan. Razón de tokens y ΔEX t ≥ 2 con el mismo bootstrap
pareado por diálogo que la compuerta (10 000 remuestras, semilla 2026). Solo cifras agregadas: ni preguntas ni SQL.

Uso (desde artefacto/):
  uv run python resultados/ehrseqsql/agregado.py --a <run Ag> --b <run Ag+E2> \
      --data-root ../datos_externos/ehrseqsql/raiz
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import random
import sqlite3
from pathlib import Path

from schema_agent.data.sample import read_sample
from schema_agent.data.schema import get_schema
from schema_agent.factorial.report import state_provenance
from schema_agent.gate.stats import DEFAULT_RESAMPLES, DEFAULT_SEED, LEVEL, _percentile
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.paths import ARTEFACTO, RESULTADOS
from schema_agent.runlog.store import RunStore, atomic_write
from schema_agent.scale.ratio import TokenRatioBootstrap, turn_input_tokens
from schema_agent.state.params import StateParams

AQUI = Path(__file__).resolve().parent
MUESTRA = RESULTADOS / "muestras" / "ehrseqsql_test_s2026_n150.json"


def rescore(records, m: OfficialMetrics):
    return [dataclasses.replace(r, ex=m.score_ex(r.db_id, r.output.sql or "", r.gold_sql)) for r in records]


def ex_t2(records) -> dict:
    """EX en t ≥ 2 con intervalo por bootstrap de diálogos (mismas remuestras y semilla que la compuerta)."""
    by: dict[int, list[int]] = {}
    for r in records:
        if r.turn >= 2:
            by.setdefault(r.dialogue_index, []).append(r.ex)
    keys = sorted(by)
    hits, tot = [sum(by[k]) for k in keys], [len(by[k]) for k in keys]
    rng, n, vals = random.Random(DEFAULT_SEED), len(keys), []
    for _ in range(DEFAULT_RESAMPLES):
        idx = rng.choices(range(n), k=n)
        vals.append(100 * sum(hits[i] for i in idx) / sum(tot[i] for i in idx))
    vals.sort()
    a = (1 - LEVEL) / 2
    return {
        "pct": round(100 * sum(hits) / sum(tot), 4),
        "low": round(_percentile(vals, a), 4),
        "high": round(_percentile(vals, 1 - a), 4),
        "correct": sum(hits),
        "total": sum(tot),
    }


def resumen(run_id: str, records, recorded) -> dict:
    run = RunStore(run_id).read_run()
    n = len(records)
    usd = sum(r.output.totals()["usd"] for r in recorded)
    return {
        "run_id": run_id,
        "config": run.config,
        "model": run.model,
        "turns": n,
        "ex_all_pct": round(100 * sum(r.ex for r in records) / n, 4),
        "ex_t2": ex_t2(records),
        "ex_harness_t2_pct": round(
            100 * sum(r.ex for r in recorded if r.turn >= 2) / sum(1 for r in recorded if r.turn >= 2), 4
        ),
        "input_tokens_per_turn": round(sum(turn_input_tokens(r) for r in records) / n, 2),
        "empty_or_overflow_turns": sum(1 for r in recorded if r.status != "ok"),
        "llm_calls_per_turn": round(sum(len(r.output.llm_calls) for r in recorded) / n, 4),
        "first_query_zero_rows_turns": sum(1 for r in recorded if r.output.details["agentic"]["first"]["n_rows"] == 0),
        "full_schema_fallback_turns": sum(
            1 for r in recorded if (r.output.details.get("restricted") or {}).get("full_schema")
        ),
        "schema_tables_per_turn": round(sum(r.output.details["schema_size"]["tables"] for r in recorded) / n, 4),
        "usd_llm": round(usd, 6),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="ejecución de Ag (A-min)")
    ap.add_argument("--b", required=True, help="ejecución de Ag+E2 (A-min-estado-col)")
    ap.add_argument("--data-root", required=True)
    args = ap.parse_args()
    m = OfficialMetrics(args.data_root)
    sample = read_sample(MUESTRA, args.data_root)
    raw_a, raw_b = RunStore(args.a).read_turns(), RunStore(args.b).read_turns()
    a, b = rescore(raw_a, m), rescore(raw_b, m)
    gold_ok = sum(m.score_ex(r.db_id, r.gold_sql, r.gold_sql) for r in raw_a)
    db = sqlite3.connect(f"file:{m.db_file(raw_a[0].db_id)}?mode=ro", uri=True)
    gold_empty = sum(1 for r in raw_a if not db.execute(r.gold_sql).fetchmany(1))
    db.close()
    est = TokenRatioBootstrap().estimate(a, b).to_dict()
    theta = StateParams.load(ARTEFACTO / "config" / "estado_col.toml").theta
    prov = state_provenance(raw_b, lambda d: get_schema(d, args.data_root), theta)
    out = {
        "etiqueta": "exploratorio, sin veredicto (005, US4; EHR-SeqSQL, partición aleatoria test)",
        "muestra": {
            "path": str(MUESTRA.relative_to(RESULTADOS.parent)),
            "sha256_fuente": sample.source_sha256,
            "dialogos": len(sample.dialogues),
            "turnos": sum(d["n_turns"] for d in sample.dialogues),
        },
        "metrica_ex": "OfficialMetrics.score_ex (eval_exec_match oficial sin analizar la referencia)",
        "referencia_contra_si_misma_ex_pct": round(100 * gold_ok / len(raw_a), 4),
        "referencia_sin_filas_turnos": gold_empty,
        "a": resumen(args.a, a, raw_a),
        "b": resumen(args.b, b, raw_b),
        "procedencia_estado_b": {"turns": prov["turns"], "matched": prov["matched"], "pct": prov["pct"]},
        "bootstrap": est,
    }
    dest = AQUI / f"s{sample.seed}_n{sample.n}" / "resumen_agregado.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(dest, json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
