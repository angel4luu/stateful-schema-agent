# ruff: noqa  — compuerta agrupada de la confirmación final (R20): se congela con el registro previo
"""Uso: python compuerta.py PREREG ETIQUETA:A-min:A-min-estado-col:RAÍZ [...]  (RAÍZ relativa a artefacto/).

Criterios de FR-014 sin cambios, sobre las partes agrupadas (diálogos distintos entre partes): límite superior del
IC 95 % de la razón de tokens < 0,70; límite inferior de ΔEX t ≥ 2 > −2 pp; G1(b) ≥ 95 %; procedencia 100 %.
Bootstrap pareado por diálogo de `TokenRatioBootstrap` (10 000 remuestras, semilla 2026)."""
import dataclasses
import json
import sys
from functools import partial
from pathlib import Path

from schema_agent.data.schema import get_schema
from schema_agent.factorial.report import state_provenance
from schema_agent.gate.tuning import table_recall_from_records
from schema_agent.harness.runner import check_prereg
from schema_agent.paths import ARTEFACTO, RUNS
from schema_agent.runlog.store import RunStore
from schema_agent.scale.ratio import TokenRatioBootstrap
from schema_agent.state.params import StateParams

ESTADO_COL = ARTEFACTO / "config" / "estado_col.toml"
prereg = check_prereg(sys.argv[1], ARTEFACTO.parent) if sys.argv[1] != "-" else None
params = StateParams.load(ESTADO_COL)
A, B, partes = [], [], {}
g_ok = g_n = prov_ok = prov_n = 0
for k, spec in enumerate(sys.argv[2:]):
    tag, ra, rb, root = spec.split(":")
    sa, sb = RunStore(ra, RUNS), RunStore(rb, RUNS)
    runa, runb = sa.read_run(), sb.read_run()
    assert runa.config == "A-min" and runb.config == "A-min-estado-col", (runa.config, runb.config)
    assert runa.sample == runb.sample and runa.model == runb.model
    if prereg:
        for r in (runa, runb):
            assert r.prereg and r.prereg["sha256"] == prereg["sha256"], f"{r.run_id} sin este registro previo"
    a, b = sa.read_turns(), sb.read_turns()
    schema_of = partial(get_schema, root=ARTEFACTO / root)
    rec = table_recall_from_records(b, schema_of)
    prov = state_provenance(b, schema_of, params.theta)
    g_ok += rec.complete; g_n += rec.turns
    prov_ok += prov["matched"]; prov_n += prov["turns"]
    partes[tag] = {"a": ra, "b": rb, "bootstrap": TokenRatioBootstrap().estimate(a, b).to_dict(), "g1b_pct": rec.pct,
                   "procedencia_pct": prov["pct"]}
    off = (k + 1) * 1_000_000  # dev y train comparten índices: cada parte en su propio rango
    A += [dataclasses.replace(r, dialogue_index=r.dialogue_index + off) for r in a]
    B += [dataclasses.replace(r, dialogue_index=r.dialogue_index + off) for r in b]
bs = TokenRatioBootstrap().estimate(A, B).to_dict()
g1b = 100 * g_ok / g_n
prov_pct = 100 * prov_ok / prov_n
crit = {
    "eficiencia": {"valor": bs["ratio_high"], "umbral": "< 0,70", "cumple": bs["ratio_high"] < 0.70},
    "no_inferioridad": {"valor": bs["ex"]["low_pp"], "umbral": "> −2 pp", "cumple": bs["ex"]["low_pp"] > -2.0},
    "g1b": {"valor": round(g1b, 2), "umbral": "≥ 95 %", "cumple": g1b >= 95.0},
    "procedencia": {"valor": round(prov_pct, 2), "umbral": "100 %", "cumple": prov_ok == prov_n},
}
out = {"registro_previo": prereg, "agrupado": bs, "criterios": crit, "partes": partes,
       "veredicto": "superada" if all(c["cumple"] for c in crit.values()) else "no superada"}
print(json.dumps(out, ensure_ascii=False, indent=2))
