"""LexicalCandidates (T012; R5): coincidencia léxica entre la pregunta y los nombres de tablas y columnas."""

from __future__ import annotations

import pytest

from schema_agent.context.candidates import LexicalCandidates, normalize_words, split_name
from schema_agent.data.schema import get_schema

from ._schemas import make_schema


class TestWords:
    @pytest.mark.parametrize(
        ("text", "words"),
        [
            ("Show the names of all SINGERS!", ["nam", "singer"]),
            ("Which stadiums have a capacity above 5000?", ["stadium", "capaciti", "5000"]),
            ("classes, countries and boxes", ["class", "countri", "box"]),
            ("is it on?", []),  # palabras vacías y de menos de 3 letras
        ],
    )
    def test_question_words(self, text: str, words: list[str]) -> None:
        assert normalize_words(text) == words

    @pytest.mark.parametrize(
        ("name", "words"),
        [
            ("singer_in_concert", ["singer", "concert"]),
            ("StadiumID", ["stadium"]),
            ("Price_in_Dollars", ["pric", "dollar"]),
            ("HomeTeamName", ["hom", "team", "nam"]),
        ],
    )
    def test_name_words(self, name: str, words: list[str]) -> None:
        assert split_name(name) == words


class TestScores:
    def test_table_name_scores_two_column_one(self) -> None:
        got = LexicalCandidates().candidates("Which concerts were held in each year?", make_schema(), 5)
        # concert: 2 (nombre) + 1 (concert_id) + 1 (concert_name) + 1 (year);
        # singer_in_concert: 2 (palabra «concert» del nombre) + 1 (concert_id)
        assert got == [("concert", 5), ("singer_in_concert", 3)]

    def test_top_k_and_ties_by_name(self) -> None:
        got = LexicalCandidates().candidates("name", make_schema(), 2)
        # concert (concert_name), museum, singer y stadium puntúan 1; empate por nombre y K = 2
        assert got == [("concert", 1), ("museum", 1)]

    def test_no_match_gives_no_candidates(self) -> None:
        assert LexicalCandidates().candidates("How many?", make_schema(), 3) == []


class TestPluralMatching:
    """Revisión de T043, hallazgo 1: «movies» y «courses» deben coincidir con las tablas `movie` y `course`."""

    @pytest.mark.parametrize(
        ("plural", "singular_form"),
        [
            ("movies", "movie"),
            ("courses", "course"),
            ("purchases", "purchase"),
            ("nurses", "nurse"),
            ("franchises", "franchise"),
            ("companies", "company"),
            ("classes", "class"),
            ("boxes", "box"),
            ("singers", "singer"),
        ],
    )
    def test_plural_and_singular_share_the_key(self, plural: str, singular_form: str) -> None:
        assert normalize_words(plural) == normalize_words(singular_form) == split_name(singular_form)

    def test_plural_question_finds_singular_table(self, sparc_root) -> None:
        schema = get_schema("movie_1", sparc_root)
        got = dict(LexicalCandidates().candidates("Show all movies directed by Steven Spielberg", schema, 3))
        assert "movie" in got
