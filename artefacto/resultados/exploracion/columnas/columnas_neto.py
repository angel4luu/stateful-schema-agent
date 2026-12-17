# ruff: noqa  — script de análisis posterior (R17), guardado tal como se ejecutó
import sys

sys.path.insert(0, sys.argv[1])
from columnas import load, ncols

pairs = [
    ("ajuste emb", "20261202-175141", "20261203-201715"),
    ("ajuste estado", "20261202-175141", "20261202-175417"),
    ("confirmación", "20261202-230656", "20261203-013051"),
    ("rescate", "20261203-103152", "20261203-114448"),
]
print(
    "turnos t>=2 perdidos/ganados frente a A-min en los que el SQL con estado tiene menos columnas que la referencia y el de A-min no (y al revés)"
)
for n, a, b in pairs:
    A, B = load(a), load(b)
    k = [x for x in A if x[1] >= 2]

    def under(R, x):
        g, p = ncols(R[x]["gold_sql"]), ncols(R[x]["output"]["sql"])
        return g is not None and p is not None and p < g

    lost = [x for x in k if A[x]["ex"] and not B[x]["ex"]]
    won = [x for x in k if B[x]["ex"] and not A[x]["ex"]]
    lu = sum(under(B, x) and not under(A, x) for x in lost)
    wu = sum(under(A, x) and not under(B, x) for x in won)
    print(
        f" {n:14s} n={len(k)}: perdidos {len(lost)} (de ellos por menos columnas {lu}), ganados {len(won)} (A-min con menos columnas {wu}); neto por columnas {wu - lu:+d} = {100 * (wu - lu) / len(k):+.2f} pp; neto total {len(won) - len(lost):+d} = {100 * (len(won) - len(lost)) / len(k):+.2f} pp"
    )
