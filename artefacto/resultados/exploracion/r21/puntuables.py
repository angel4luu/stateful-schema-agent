# ruff: noqa  — referencias de los diálogos elegibles que la evaluación oficial no puntúa en el límite (R21)
# Cada referencia se puntúa contra sí misma en la raíz ampliada; las que no terminan en LIMITE_S segundos de CPU
# excluyen su diálogo (la comparación de resultados de test-suite-sql-eval no termina en algún SELECT * ancho).
import json, multiprocessing as mp, signal

from schema_agent.data.sparc import load_dialogues
from schema_agent.metrics.official import OfficialMetrics
from schema_agent.paths import ARTEFACTO

LIMITE_S = 120
ROOT = ARTEFACTO.parent / "datos_externos" / "cosql_ampliado" / "n100"
OUT = ARTEFACTO / "resultados/exploracion/r21/puntuables.json"
_m = None


class Limite(Exception):
    pass


def _alarma(*_):
    raise Limite


def puntua(job):
    global _m
    if _m is None:
        _m = OfficialMetrics(ROOT)
        signal.signal(signal.SIGALRM, _alarma)
    idx, t, db, g = job
    signal.alarm(LIMITE_S)
    try:
        s = _m.score_turn(db, g, g)
        return idx, t, "ok" if s.qm and s.ex else "no_puntua"
    except Limite:
        return idx, t, "limite"
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    el = set(json.load(open(ARTEFACTO / "resultados/exploracion/r21/elegibles.json"))["indices"])
    ds = [d for d in load_dialogues("train", ROOT) if d.index in el]
    jobs = [(d.index, t, d.db_id, g) for d in ds for t, g in enumerate(d.gold_sql, 1)]
    with mp.Pool(16) as pool:
        res = pool.map(puntua, jobs, chunksize=4)
    lim = sorted({i for i, _, r in res if r == "limite"})
    out = {"limite_s": LIMITE_S, "turnos": len(res), "no_puntuan_100": sum(r == "no_puntua" for *_, r in res),
           "dialogos_fuera_por_limite": lim, "turnos_fuera_por_limite": [[i, t] for i, t, r in res if r == "limite"]}
    print(json.dumps(out))
    json.dump(out, open(OUT, "w"))
