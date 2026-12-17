# ruff: noqa  — muestra del gate de A-min-estado-col en CoSQL train (R21): rondas por base con semilla 2026
import json
import random
import sys
from collections import defaultdict

from schema_agent.data.sample import Sample, write_sample
from schema_agent.data.sparc import load_dialogues, sha256_file, split_path
from schema_agent.paths import ARTEFACTO, MUESTRAS

N = int(sys.argv[1])
SRC = ARTEFACTO.parent / "datos_externos" / "cosql" / "raiz"
el = set(json.load(open(ARTEFACTO / "resultados/exploracion/r21/elegibles.json"))["indices"])
el -= set(json.load(open(ARTEFACTO / "resultados/exploracion/r21/puntuables.json"))["dialogos_fuera_por_limite"])
by_db = defaultdict(list)
for d in load_dialogues("train", SRC):
    if d.index in el:
        by_db[d.db_id].append(d)
rng = random.Random(2026)
dbs = sorted(by_db)
rng.shuffle(dbs)
for db in dbs:
    rng.shuffle(by_db[db])
order, r = [], 0
while len(order) < len(el):
    order += [by_db[db][r] for db in dbs if r < len(by_db[db])]
    r += 1
chosen = order[:N]
rows = [{"index": d.index, "db_id": d.db_id, "n_turns": d.n_turns} for d in chosen]
s = Sample(split="train", seed=2026, n=N, source_sha256=sha256_file(split_path("train", SRC)), dialogues=rows,
           group="r21_cosql", criteria="CoSQL train (sql_state_tracking), diálogos de 2 o más turnos sin referencias que "
           "fallen en la base original (elegibles.json) ni que la evaluación oficial deje de puntuar en 120 s "
           "(puntuables.json); bases barajadas con la semilla 2026 y diálogos barajados dentro "
           "de cada base; rondas de un diálogo por base; los N primeros (R21).")
p = write_sample(s, MUESTRAS / f"r21_cosql_s2026_n{N}.json")
print(p.name, N, "bases", len({d.db_id for d in chosen}), "turnos", sum(d.n_turns for d in chosen),
      "t>=2", sum(d.n_turns - 1 for d in chosen))
