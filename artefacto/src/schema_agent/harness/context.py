"""Contexto común de `arnes estimate`, `arnes run` y la estimación de la interfaz: muestra, diálogos, cliente y
configuración."""

from __future__ import annotations

import inspect
from functools import partial
from pathlib import Path
from typing import Any

from schema_agent.configs.base import Configuration, factory_of, get_config
from schema_agent.data.sample import Sample, read_sample, sample_dialogues
from schema_agent.data.schema import get_schema
from schema_agent.llm.client import LLMClient, make_client
from schema_agent.models import Dialogue


def config_kwargs(name: str, client: LLMClient, root: Path | str | None) -> dict[str, Any]:
    """Argumentos de la fábrica de `name` con la raíz de datos (005, R2), sin tocar el código congelado: se pasa como
    `root` si la fábrica lo acepta (A-min, A-min-estado) o como `schema_of` ligado a la raíz (B1-min, B2-min, C-min).
    A0 y P reciben el esquema en la entrada del turno, que el arnés ya construye con la raíz."""
    kwargs: dict[str, Any] = {"client": client}
    if root is None:
        return kwargs
    params = inspect.signature(factory_of(name)).parameters
    if "root" in params:
        kwargs["root"] = root
    elif "schema_of" in params:
        kwargs["schema_of"] = partial(get_schema, root=root)
    return kwargs


def load_context(
    config: str, sample_path: Path | str, model: str, root: Path | str | None = None
) -> tuple[Sample, list[Dialogue], LLMClient, Configuration]:
    sample = read_sample(sample_path, root)  # los diálogos salen de la raíz de datos (CoSQL, R21)
    dialogues = sample_dialogues(sample, root)
    client = make_client(model, dialogues)
    return sample, dialogues, client, get_config(config, **config_kwargs(config, client, root))
