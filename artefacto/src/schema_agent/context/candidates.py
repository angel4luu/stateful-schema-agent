"""Tablas candidatas para la pregunta (R5): fuente intercambiable detrás de `CandidateSource`.

`LexicalCandidates` es la de S2: coincidencia de palabras entre la pregunta y los nombres de tablas y columnas, sin
*embeddings* ni contenido de la base (decisión de la autora, 2026-12-01). S4 añade otras con el mismo protocolo.
"""

from __future__ import annotations

import re
from typing import Protocol

from schema_agent.data.schema import DbSchema

MIN_LEN = 3
TABLE_WORD_POINTS = 2
COLUMN_POINTS = 1

# Lista fija de palabras vacías (inglés de SParC): preguntas, determinantes, preposiciones y verbos de petición.
STOPWORDS = frozenset(
    """
    a about above after all also an and any are as at be been before below between both but by can could did do does
    each either every few find for from give had has have her here hers him his how into is it its list many me more
    most much my not of off on once only or other our out over please show some such tell than that the their them then
    there these they this those through to too under until up very was were what when where which while who whom whose
    why will with would you your return display
    """.split()  # noqa: SIM905 — lista legible en bloque
)

_WORD = re.compile(r"[a-z0-9]+")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")


def singular(word: str) -> str:
    """Reducción del plural simple (-s, -es, -ies)."""
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("sses", "shes", "ches", "xes", "zes")) or (word.endswith("ses") and len(word) > 4):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def match_key(word: str) -> str:
    """Clave de coincidencia tras `singular`: quita una «e» final y cambia una «y» final por «i», de modo que la forma
    reducida de un plural coincide con la del singular («movies» → movy → movi; «movie» → movi; «courses» → cours;
    «course» → cours). `normalize_words` y `split_name` la aplican, así que pregunta y nombres comparten una sola forma
    (revisión de T043)."""
    if len(word) > 3 and word.endswith("e"):
        return word[:-1]
    if len(word) > 3 and word.endswith("y"):
        return word[:-1] + "i"
    return word


def _keep(words: list[str]) -> list[str]:
    out: list[str] = []
    for w in words:
        if len(w) >= MIN_LEN and w not in STOPWORDS:
            s = match_key(singular(w))
            if s not in out:
                out.append(s)
    return out


def normalize_words(text: str) -> list[str]:
    """Claves de la pregunta: minúsculas, alfanuméricas, sin vacías ni cortas, en singular y con `match_key`, sin
    repetir."""
    return _keep(_WORD.findall(text.lower()))


def split_name(name: str) -> list[str]:
    """Palabras de un nombre de tabla o columna: por `_` y por mayúsculas internas, con la misma reducción."""
    return _keep([w.lower() for part in name.split("_") for w in _CAMEL.findall(part)])


class CandidateSource(Protocol):
    def candidates(self, question: str, schema: DbSchema, k: int) -> list[tuple[str, int]]:
        """Hasta `k` tablas (nombre, puntuación > 0), de mayor a menor puntuación y, a igualdad, por nombre."""
        ...


class LexicalCandidates:
    """2 puntos por palabra del nombre de la tabla presente en la pregunta; 1 por columna con alguna palabra en ella."""

    def candidates(self, question: str, schema: DbSchema, k: int) -> list[tuple[str, int]]:
        words = set(normalize_words(question))
        scored = []
        for table in schema.tables:
            score = TABLE_WORD_POINTS * sum(w in words for w in split_name(table))
            score += COLUMN_POINTS * sum(bool(words & set(split_name(c))) for c in schema.columns[table])
            if score > 0:
                scored.append((table, score))
        scored.sort(key=lambda ts: (-ts[1], ts[0]))
        return scored[:k]
