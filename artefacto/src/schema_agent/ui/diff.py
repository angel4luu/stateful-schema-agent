"""Diferencias por palabras entre el SQL producido y el de referencia (T051, DiffSql)."""

from __future__ import annotations

from difflib import SequenceMatcher


def word_diff(pred: str, gold: str) -> tuple[list[tuple[str, bool]], list[tuple[str, bool]]]:
    """Devuelve (palabras del producido, palabras de la referencia), cada una con True si no está en la otra.
    La comparación ignora mayúsculas; el texto se muestra tal cual."""
    p, g = pred.strip().rstrip(";").split(), gold.strip().rstrip(";").split()  # el «;» final no es diferencia
    sm = SequenceMatcher(a=[w.lower() for w in p], b=[w.lower() for w in g], autojunk=False)
    pm, gm = [True] * len(p), [True] * len(g)
    for block in sm.get_matching_blocks():
        for k in range(block.size):
            pm[block.a + k] = False
            gm[block.b + k] = False
    return list(zip(p, pm, strict=False)), list(zip(g, gm, strict=False))
