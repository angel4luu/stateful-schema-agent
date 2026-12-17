# ruff: noqa  — diálogos elegibles de CoSQL train para el gate de A-min-estado-col (R21)
import json
from collections import Counter

from schema_agent.data.sparc import db_path, load_dialogues
from schema_agent.paths import ARTEFACTO
from schema_agent.harness.sql_exec import execute

SRC = ARTEFACTO.parent / "datos_externos" / "cosql" / "raiz"
ds = load_dialogues("train", SRC)
bad = {d.index for d in ds if any(not execute(db_path(d.db_id, SRC), q).ok for q in d.gold_sql)}
el = [d for d in ds if d.n_turns >= 2 and d.index not in bad]
out = {"dialogos": len(ds), "con_referencia_fallida": len(bad), "de_1_turno": sum(d.n_turns < 2 for d in ds),
       "elegibles": len(el), "turnos": sum(d.n_turns for d in el), "turnos_t2": sum(d.n_turns - 1 for d in el),
       "bases": len({d.db_id for d in el}), "por_turnos": dict(sorted(Counter(min(d.n_turns, 6) for d in el).items())),
       "indices": [d.index for d in el]}
print(json.dumps({k: v for k, v in out.items() if k != "indices"}, ensure_ascii=False))
json.dump(out, open(ARTEFACTO / "resultados/exploracion/r21/elegibles.json", "w"), ensure_ascii=False)
