# ruff: noqa  — muestras de la confirmación final de A-min-estado-col (R20), deterministas, sin azar
import glob
import json

from schema_agent.data.sample import Sample, write_sample
from schema_agent.data.sparc import load_dialogues, sha256_file, split_path
from schema_agent.paths import MUESTRAS

groups = json.loads((MUESTRAS / "s2_grupos_s2026.json").read_text(encoding="utf-8"))["groups"]
group_of = {db: g for g, dbs in groups.items() for db in dbs}
used = set()
for f in sorted(glob.glob(str(MUESTRAS / "*.json"))):
    d = json.load(open(f))
    if d.get("split") == "train":
        used |= {x["index"] for x in d.get("dialogues", [])}


def row(d):
    return {"index": d.index, "db_id": d.db_id, "n_turns": d.n_turns}


def write(name, split, rows, criteria):
    s = Sample(split=split, seed=2026, n=len(rows), source_sha256=sha256_file(split_path(split)), dialogues=rows,
               group="r20", criteria=criteria)
    print(write_sample(s, MUESTRAS / name).name, len(rows), sum(r["n_turns"] for r in rows),
          sum(r["n_turns"] - 1 for r in rows))


dev = [row(d) for d in load_dialogues("dev") if d.n_turns >= 2]
write(f"r20_dev_s2026_n{len(dev)}.json", "dev", dev,
      "Todos los diálogos de SParC dev con 2 o más turnos, en el orden del archivo (R20).")
rest = [d for d in load_dialogues("train") if d.index not in used and d.n_turns >= 2]
pool = [row(d) for d in rest if group_of.get(d.db_id) in ("tuning", "confirmation")]
resc = [row(d) for d in rest if group_of.get(d.db_id) == "rescue"]
assert len(pool) + len(resc) == len(rest)
crit = ("Diálogos de train de 2 o más turnos de las bases de los grupos {}, que no están en ninguna muestra anterior "
        "(todas de 2 turnos, pues R6 tomó antes los de 3 o más), en el orden del archivo (R20).")
write(f"r20_resto_s2026_n{len(pool)}.json", "train", pool, crit.format("de ajuste y de confirmación"))
write(f"r20_resto_rescate_s2026_n{len(resc)}.json", "train", resc, crit.format("de rescate"))
