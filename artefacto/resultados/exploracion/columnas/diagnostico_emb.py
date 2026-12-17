# ruff: noqa  — script de análisis posterior (R17), guardado tal como se ejecutó
import glob
import itertools
import json
import re
from collections import Counter


def load(p):
    return {(x["dialogue_index"], x["turn"]): x for x in map(json.loads, open(glob.glob(f"runs/{p}*/turns.jsonl")[0]))}


def disc(R1, R2, t2=True):
    k = [x for x in R1 if (x[1] >= 2 or not t2) and x in R2]
    return sum(R1[x]["ex"] != R2[x]["ex"] for x in k) / len(k) * 100, len(k)


print("== 1. Turnos t>=2 en que cambia el acierto (EX)")
P = [load(r) for r in ("20261130-153049", "20261130-155917", "20261130-160115", "20261130-160312")]
v = [disc(a, b) for a, b in itertools.combinations(P, 2)]
print(
    f" P idéntica repetida (4 ejecuciones, {v[0][1]} turnos): {min(x[0] for x in v):.1f}–{max(x[0] for x in v):.1f} %"
)
L = {
    n: load(r)
    for n, r in [
        ("orig", "20261202-105516"),
        ("n20", "20261202-170319"),
        ("n50", "20261202-164325"),
        ("n100", "20261202-175141"),
    ]
}
for a, b in [("n20", "n50"), ("n50", "n100"), ("n20", "n100")]:
    print(f" A-min {a} vs {b} (cambian solo tablas de distracción): {disc(L[a], L[b])[0]:.1f} %")
A = L["n100"]
S = load("20261202-175417")
M = load("20261203-155004")
E = load("20261203-201715")
for n, R in [("A-min-estado", S), ("A-min-estado-amp", M), ("A-min-estado-emb", E)]:
    print(f" A-min vs {n}: {disc(A, R)[0]:.1f} %")
print(f" A-min-estado vs A-min-estado-emb: {disc(S, E)[0]:.1f} %")
print(
    " EX t>=2 de A-min por nivel:",
    {n: round(100 * sum(R[x]["ex"] for x in R if x[1] >= 2) / sum(1 for x in R if x[1] >= 2), 1) for n, R in L.items()},
)
keys = [x for x in E if x[1] >= 2]
lost = [x for x in keys if A[x]["ex"] and not E[x]["ex"]]
won = [x for x in keys if E[x]["ex"] and not A[x]["ex"]]
print("\n== 2. Cascada: ¿el historial ya era distinto?")


def same_hist(x, R1, R2):
    return R1[x]["input"]["previous_predicted_sql"] == R2[x]["input"]["previous_predicted_sql"]


def prev_ok(x, R):
    return all(R[(x[0], u)]["ex"] for u in range(1, x[1]))


for n, S_ in [("perdidos", lost), ("ganados", won)]:
    c = Counter(("historial igual" if same_hist(x, A, E) else "historial distinto") for x in S_)
    c2 = Counter(("emb falló antes" if not prev_ok(x, E) else "emb acertó todo antes") for x in S_)
    print(f" {n} {len(S_)}: {dict(c)} | {dict(c2)}")
print("\n== 3. En qué difiere el SQL de los perdidos (emb mal, A-min bien)")


def ncols(s):
    m = re.match(r"\s*select\s+(distinct\s+)?(.*?)\s+from\s", s, re.I | re.S)
    return len(m.group(2).split(",")) if m else None


def feats(s):
    s = s.lower()
    return {
        "distinct": "distinct" in s,
        "order": "order by" in s,
        "limit": " limit " in s,
        "group": "group by" in s,
        "where": " where " in s,
        "join": " join " in s,
        "cols": ncols(s),
    }


cat = Counter()
for x in lost:
    g, a, e = (feats(E[x]["gold_sql"]), feats(A[x]["output"]["sql"]), feats(E[x]["output"]["sql"]))
    diff = [k for k in g if e[k] != g[k] and a[k] == g[k]]
    cat.update(diff or ["otra (valores, tablas o condición distinta)"])
print(" ", dict(cat))
print("\n== 4. Turnos escalados al esquema completo")
esc = [x for x in E if "escalated" in E[x]["output"]["details"]["agentic"]]
tr = Counter(E[x]["output"]["details"]["agentic"]["escalated"]["trigger"] for x in esc)
f = lambda R, K: 100 * sum(R[x]["ex"] for x in K) / len(K)
print(f" {len(esc)} turnos {dict(tr)}: EX emb {f(E, esc):.1f} %, A-min {f(A, esc):.1f} %")
emp = [x for x in esc if E[x]["output"]["details"]["agentic"]["escalated"]["trigger"] == "empty"]
if emp:
    print(
        f"   por cero filas ({len(emp)}): EX emb {f(E, emp):.1f} %, A-min {f(A, emp):.1f} %, ¿la referencia da 0 filas? ver nota"
    )
noesc = [x for x in keys if x not in esc]
print(
    f" no escalados t>=2 ({len(noesc)}): EX emb {f(E, noesc):.1f} %, A-min {f(A, noesc):.1f} %, A-min-estado {f(S, noesc):.1f} %"
)
print("\n== 5. Ejemplos de perdidos con historial igual")
for x in [y for y in lost if same_hist(y, A, E)][:6]:
    print(
        f" #{x} P: {E[x]['input']['question']}\n   ref : {E[x]['gold_sql'][:150]}\n   Amin: {A[x]['output']['sql'][:150]}\n   emb : {E[x]['output']['sql'][:150]}"
    )
