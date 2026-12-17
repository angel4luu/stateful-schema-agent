"""Catálogo de configuraciones desde el registro (T010; FR-020, R10)."""

from __future__ import annotations

import pytest

from schema_agent.configs import base
from schema_agent.configs.base import PLANNED, CatalogueEntry, Configuration, catalogue, register
from schema_agent.models import ConfigOutput, TurnInput


def make_config(name: str, sprint: str) -> type[Configuration]:
    class Dummy(Configuration):
        label = name
        description = f"prueba {name}"

        def start_dialogue(self, db_id: str) -> None:
            pass

        def answer(self, turn_input: TurnInput) -> ConfigOutput:
            return ConfigOutput(sql="", raw_response="")

    Dummy.name = name
    Dummy.sprint = sprint
    return Dummy


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    base._load_builtin()
    copy = dict(base._REGISTRY)
    monkeypatch.setattr(base, "_REGISTRY", copy)
    return copy


def test_p_is_built_with_its_attributes() -> None:
    first = catalogue()[0]
    assert first == CatalogueEntry(name="P", label="P", description=first.description, sprint="S1", built=True)
    assert first.description


def test_planned_after_built_in_thesis_order() -> None:
    planned = [e for e in catalogue() if not e.built]
    assert [(e.name, e.sprint) for e in planned] == [("A", "S5"), ("C", "S5"), ("R", "S6")]
    assert all(e.description for e in planned)
    assert [e.name for e in PLANNED] == ["A", "C", "R"]


def test_new_registration_appears_without_touching_the_ui(registry: dict[str, object]) -> None:
    register("X-min")(make_config("X-min", "S2"))
    register("A")(make_config("A", "S3"))
    names = [(e.name, e.built) for e in catalogue()]
    built = [n for n, b in names if b]
    assert (
        built[0] == "P" and built[-1] == "A-min-estado-col-ej3v"
    )  # por sprint (S1, S2, S3, S4, S4b) y orden de registro
    # X-min es la última de S2 (registrada después de las de S2 del código); después, las de S3 en orden de registro
    # y las de S4 y S4b (006).
    assert built[built.index("X-min") + 1 :] == [
        "A-min",
        "A-min-estado",
        "A",
        "A-min-estado-esq",
        "A-min-estado-amp",
        "A-min-estado-emb",
        "A-min-estado-col",
        "A-min-r1",
        "A-min-r2",
        "A-min-r3",
        "A-min-estado-col-r1",
        "A-min-estado-col-r2",
        "A-min-estado-col-r3",
        "A-min-ej1",
        "A-min-ej2",
        "A-min-ej3",
        "A-min-ej1v",
        "A-min-ej2v",
        "A-min-ej3v",
        "A-min-estado-col-ej1",
        "A-min-estado-col-ej2",
        "A-min-estado-col-ej3",
        "A-min-estado-col-ej1v",
        "A-min-estado-col-ej2v",
        "A-min-estado-col-ej3v",
    ]
    assert ("A", False) not in names
    assert [n for n, built in names if not built] == ["C", "R"]


def test_registration_requires_catalogue_attributes(registry: dict[str, object]) -> None:
    cls = make_config("Y", "S2")
    cls.description = ""
    with pytest.raises(ValueError, match="description"):
        register("Y")(cls)


def test_ui_uses_catalogue() -> None:
    from schema_agent.ui import views
    from schema_agent.ui.routes.runs import tabs

    assert not hasattr(views, "CONFIGS")
    t = tabs(None)
    assert [x["value"] for x in t] == [""] + [e.name for e in catalogue()]
    assert {x["value"]: x["disabled"] for x in t[1:]} == {e.name: not e.built for e in catalogue()}
    main = [x["label"] for x in t if not x["extra"]]  # códigos de la tesis; las variantes, en el grupo plegado
    assert main == ["Todas", "D", "D+S", "D+El", "D+M", "D+E", "Ag", "Ag+E1", "Ag+E2", "Ag*", "Ag*+E", "R"]
    first_planned = next(i for i, e in enumerate(catalogue()) if not e.built)
    assert t[1 + first_planned]["title"] == "Disponible en el sprint S5"
