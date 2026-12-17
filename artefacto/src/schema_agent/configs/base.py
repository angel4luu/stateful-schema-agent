"""Interfaz común de las configuraciones y registro por nombre (contracts/configuracion.md, FR-002)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass

from schema_agent.models import ConfigOutput, TurnInput


class Configuration(ABC):
    """Toda configuración (P, R, A, B1, B2, C) implementa solo esto; el arnés no conoce nada más."""

    name: str = ""
    version: str = ""
    # Catálogo de la interfaz (FR-020, R10): nombre en la pestaña, descripción y sprint en que se construye.
    label: str = ""
    description: str = ""
    sprint: str = ""

    @abstractmethod
    def start_dialogue(self, db_id: str) -> None:
        """Reinicia el estado interno al empezar un diálogo."""

    @abstractmethod
    def answer(self, turn_input: TurnInput) -> ConfigOutput:
        """Produce el SQL del turno; nunca recibe el SQL de referencia (FR-005)."""


@dataclass(frozen=True, slots=True)
class CatalogueEntry:
    name: str
    label: str
    description: str
    sprint: str
    built: bool


# Configuraciones previstas de la tesis que aún no están construidas, en el orden de las pestañas (PLAN_FASES.md).
PLANNED: tuple[CatalogueEntry, ...] = (
    CatalogueEntry("A", "A", "agente completo: valores, respaldo y vinculación comprobada", "S5", built=False),
    CatalogueEntry("C", "C", "agente completo con el estado del esquema", "S5", built=False),
    CatalogueEntry("R", "R", "referente: reimplementación de CoE-SQL", "S6", built=False),
)

_REGISTRY: dict[str, tuple[Callable[..., Configuration], CatalogueEntry]] = {}


def register(name: str, meta: type[Configuration] | None = None):
    """Decorador: registra una fábrica de configuración bajo `name`.

    Los atributos de catálogo (`label`, `description`, `sprint`) se leen de la clase decorada o, si la fábrica es una
    función, de la clase `meta`.
    """

    def deco(factory: Callable[..., Configuration]):
        if name in _REGISTRY:
            raise ValueError(f"configuración ya registrada: {name}")
        cls = meta or factory
        attrs = {k: getattr(cls, k, "") for k in ("label", "description", "sprint")}
        if missing := [k for k, v in attrs.items() if not v]:
            raise ValueError(f"{name}: faltan atributos de catálogo {missing}")
        _REGISTRY[name] = (factory, CatalogueEntry(name=name, built=True, **attrs))
        return factory

    return deco


def _load_builtin() -> None:
    # Registran sus configuraciones al importarse: P, A0, B1-min, B2-min, C-min, A-min, A-min-estado y sus variantes
    # de 005 (A-min-estado-esq y A-min-estado-amp).
    import schema_agent.agentic.config  # S3: registra "A-min" y "A-min-estado"
    import schema_agent.agentic.expanded  # 005, exploración: registra "A-min-estado-esq" y "A-min-estado-amp"
    import schema_agent.configs.a0
    import schema_agent.configs.p
    import schema_agent.configs.stateful  # noqa: F401  (registra "B1-min", "B2-min" y "C-min")
    import schema_agent.fewshot.configs as _fewshot_configs  # noqa: F401  # 007: registra A-min-ej{1,2,3}[v] y A-min-estado-col-ej{1,2,3}[v]
    import schema_agent.inherit.configs as _inherit_configs  # noqa: F401  # 006: registra A-min-r{1,2,3} y A-min-estado-col-r{1,2,3}


def get_config(name: str, **kwargs) -> Configuration:
    _load_builtin()
    if name not in _REGISTRY:
        raise KeyError(f"configuración desconocida: {name} (disponibles: {', '.join(available()) or 'ninguna'})")
    return _REGISTRY[name][0](**kwargs)


def factory_of(name: str) -> Callable[..., Configuration]:
    """Fábrica registrada de `name` (para inspeccionar sus parámetros, 005)."""
    _load_builtin()
    if name not in _REGISTRY:
        raise KeyError(f"configuración desconocida: {name}")
    return _REGISTRY[name][0]


def available() -> list[str]:
    _load_builtin()
    return sorted(_REGISTRY)


def catalogue() -> list[CatalogueEntry]:
    """Construidas (por sprint y orden de registro) y después las previstas que aún no lo están (FR-020)."""
    _load_builtin()
    built = [entry for _, entry in _REGISTRY.values()]
    order = {e.name: i for i, e in enumerate(built)}
    built.sort(key=lambda e: (e.sprint, order[e.name]))
    return built + [e for e in PLANNED if e.name not in _REGISTRY]
