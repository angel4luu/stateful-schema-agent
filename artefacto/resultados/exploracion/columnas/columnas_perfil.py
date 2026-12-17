# ruff: noqa  — script de análisis posterior (R17), guardado tal como se ejecutó
import glob
import json
import re


def load(p):
    return {(x["dialogue_index"], x["turn"]): x for x in map(json.loads, open(glob.glob(f"runs/{p}*/turns.jsonl")[0]))}


def ncols(s):
    m = re.match(r"\s*select\s+(distinct\s+)?(.*?)\s+from\s", s or "", re.I | re.S)
    if not m:
        return None
    depth = 0
    n = 1
    for ch in m.group(2):
        depth += ch == "("
        depth -= ch == ")"
        n += ch == "," and depth == 0
    return n


def prof(R):
    k = [x for x in R if x[1] >= 2]
    out = {"menos": 0, "igual": 0, "más": 0}
    exm = 0
    nm = 0
    for x in k:
        g, p = ncols(R[x]["gold_sql"]), ncols(R[x]["output"]["sql"])
        if g is None or p is None:
            continue
        c = "menos" if p < g else "más" if p > g else "igual"
        out[c] += 1
    n = sum(out.values())
    return {c: f"{100 * v / n:.1f}" for c, v in out.items()}


sets = {
    "ajuste": [
        ("A0", "20261202-171828"),
        ("A-min", "20261202-175141"),
        ("C-min", "20261202-173459"),
        ("A-min-estado", "20261202-175417"),
        ("amp", "20261203-155004"),
        ("emb", "20261203-201715"),
    ],
    "confirmación": [("A-min", "20261202-230656"), ("A-min-estado", "20261203-013051")],
    "rescate": [("A-min", "20261203-103152"), ("A-min-estado", "20261203-114448"), ("esq", "20261203-125728")],
    "ajuste nivel original": [
        ("A0", "20261202-102726"),
        ("C-min", "20261202-104220"),
        ("A-min", "20261202-105516"),
        ("A-min-estado", "20261202-111324"),
    ],
}
print("% de turnos t>=2 con menos / igual / más columnas que la referencia")
for s, L in sets.items():
    print("==", s)
    for n, r in L:
        print(f"  {n:14s}", prof(load(r)))
