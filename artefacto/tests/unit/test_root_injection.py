"""T005 (005, R2): la raíz de datos llega a C-min, A-min y A-min-estado sin cambiar su código congelado."""

from __future__ import annotations

import pytest

from fixtures.scripted import ScriptedClient
from schema_agent.configs.base import get_config
from schema_agent.data.schema import get_schema
from schema_agent.harness.context import config_kwargs
from schema_agent.models import TurnInput

from ._roots import make_root


@pytest.fixture
def root(tmp_path):
    return make_root(tmp_path / "raiz")


def ti(root, question: str = "Show the titles of albums.") -> TurnInput:
    return TurnInput(
        turn=1,
        previous_questions=[],
        previous_predicted_sql=[],
        question=question,
        schema_ddl=get_schema("toy_music", root).ddl,
        db_id="toy_music",
    )


def fenced(sql: str) -> str:
    return f"```sql\n{sql}\n```"


class TestConfigKwargs:
    def test_without_root_only_client(self):
        client = ScriptedClient(model="simulado")
        assert config_kwargs("C-min", client, None) == {"client": client}

    @pytest.mark.parametrize("name", ["A0", "P"])
    def test_single_call_without_schema_ignores_root(self, name, root):
        client = ScriptedClient(model="simulado")
        assert config_kwargs(name, client, root) == {"client": client}


class TestCMinRoot:
    def test_reads_schema_from_root(self, root):
        client = ScriptedClient(model="simulado")
        cmin = get_config("C-min", **config_kwargs("C-min", client, root))
        cmin.start_dialogue("toy_music")
        prompt = cmin.build_prompt(ti(root))
        assert "album" in prompt

    def test_default_root_does_not_know_toy_db(self, root):
        cmin = get_config("C-min", client=ScriptedClient(model="simulado"))
        with pytest.raises(Exception):  # noqa: B017  (la copia de SParC no tiene toy_music)
            cmin.build_prompt(ti(root))


class TestAgenticRoot:
    @pytest.mark.parametrize("name", ["A-min", "A-min-estado"])
    def test_executes_and_extracts_in_root(self, name, root):
        client = ScriptedClient(model="simulado", script=[fenced("SELECT title FROM album")])
        config = get_config(name, **config_kwargs(name, client, root))
        config.start_dialogue("toy_music")
        out = config.answer(ti(root))
        agentic = out.details["agentic"]
        assert out.sql == "SELECT title FROM album"
        assert agentic["correction"] is None  # se ejecutó en la raíz de juguete y devolvió filas
        assert agentic["first"]["parse_ok"] is True
        assert client.calls == 1


class TestRegression:
    def test_cmin_default_root_unchanged(self, sparc_root):
        """Con la raíz por defecto, el prompt de C-min es idéntico al de la fábrica sin raíz (S2–S3)."""
        a = get_config("C-min", client=ScriptedClient(model="simulado"))
        b = get_config("C-min", **config_kwargs("C-min", ScriptedClient(model="simulado"), None))
        turn = TurnInput(1, [], [], "How many singers are there?", get_schema("concert_singer").ddl, "concert_singer")
        assert a.build_prompt(turn) == b.build_prompt(turn)
