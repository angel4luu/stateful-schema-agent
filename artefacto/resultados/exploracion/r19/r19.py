# ruff: noqa  — regla R19 (005): confirmación + rescate agrupados frente a A-min; guardado tal como se ejecutó
import json
import sys

sys.path.insert(0, "resultados/exploracion/columnas")
from columnas import load, prof
from schema_agent.paths import RUNS
from schema_agent.runlog.store import RunStore
from schema_agent.scale.ratio import TokenRatioBootstrap

PARES = {
    "confirmación": ("20261202-230656_A-min_train_s2026", "20261204-002758_A-min-estado-col_train_s2026"),
    "rescate": ("20261203-103152_A-min_train_s2026", "20261204-025520_A-min-estado-col_train_s2026"),
}
A, B, out = [], [], {}
for nombre, (ra, rb) in PARES.items():
    a, b = RunStore(ra, RUNS).read_turns(), RunStore(rb, RUNS).read_turns()
    assert not {r.dialogue_index for r in a} & {r.dialogue_index for r in A}, "diálogos repetidos"
    A += a
    B += b
    out[nombre] = {"bootstrap": TokenRatioBootstrap().estimate(a, b).to_dict(),
                   "columnas_A": prof(load(ra[:15])), "columnas_B": prof(load(rb[:15]))}
ca = {k: v for p in PARES.values() for k, v in load(p[0][:15]).items()}
cb = {k: v for p in PARES.values() for k, v in load(p[1][:15]).items()}
out["agrupado"] = {"bootstrap": TokenRatioBootstrap().estimate(A, B).to_dict(), "columnas_A": prof(ca), "columnas_B": prof(cb),
                   "turnos_t2": sum(r.turn >= 2 for r in A)}
print(json.dumps(out, ensure_ascii=False, indent=2))
