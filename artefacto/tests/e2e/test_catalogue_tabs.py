"""Catálogo de configuraciones en la interfaz (T030, FR-020): pestañas y formulario de nueva ejecución."""

import pytest

from .conftest import make_dirs, serve

pytestmark = pytest.mark.e2e

BUILT = ["D", "D+S", "D+El", "D+M", "D+E", "Ag", "Ag+E1", "Ag+E2"]  # pestañas: códigos de la tesis
BUILT_NAMES = [
    "P",
    "A0",
    "B1-min",
    "B2-min",
    "C-min",
    "A-min",
    "A-min-estado",
    "A-min-estado-esq",
    "A-min-estado-amp",
    "A-min-estado-emb",
    "A-min-estado-col",
]  # valores del formulario
PLANNED = {"A", "C", "R"}
PLANNED_LABELS = {"Ag*", "Ag*+E", "R"}


@pytest.fixture(scope="module")
def empty(tmp_path_factory):
    runs, res = make_dirs(tmp_path_factory.mktemp("catalogo"))
    with serve(runs, res) as url:
        yield url


def test_pestanas_activas_y_planificadas(page, empty):
    page.goto(empty + "/")
    tabs = page.locator(".ar-tabs").first.locator("[role=tab]")
    tabs.first.wait_for()
    labels = [t.strip() for t in tabs.all_inner_texts()]
    assert labels[0] == "Todas"
    active = [lab for lab, t in zip(labels, tabs.all(), strict=True) if t.is_enabled()]
    disabled = {lab for lab, t in zip(labels, tabs.all(), strict=True) if not t.is_enabled()}
    assert active == ["Todas", *BUILT]  # S1, S2 y S3, cada sprint en orden de registro
    assert disabled == PLANNED_LABELS
    for t in tabs.all():
        if not t.is_enabled():
            assert (t.get_attribute("title") or "").startswith("Disponible en el sprint")


def test_pestana_filtra_por_configuracion(page, empty):
    page.goto(empty + "/")
    page.get_by_role("tab", name="D+M", exact=True).click()
    page.wait_for_url("**/?config=B2-min")  # la lista se filtra por HTMX
    page.goto(empty + "/?config=B2-min")  # al cargar la URL, la pestaña aparece seleccionada
    assert page.get_by_role("tab", name="D+M", exact=True).get_attribute("aria-selected") == "true"


def test_formulario_ofrece_las_nuevas(page, empty):
    page.goto(empty + "/new?model=simulado")
    options = page.locator("select[name=config] option")
    options.first.wait_for(state="attached")
    enabled = {o.get_attribute("value") for o in options.all() if o.get_attribute("disabled") is None}
    off = {o.get_attribute("value") for o in options.all() if o.get_attribute("disabled") is not None}
    assert set(BUILT_NAMES) <= enabled
    assert off == PLANNED
