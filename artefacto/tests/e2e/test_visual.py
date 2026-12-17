"""Capturas de las cuatro pantallas y de `/_componentes`, en tema claro y oscuro (T044, FR-021).

Se comparan con las imágenes de referencia de `tests/e2e/snapshots/`. Si una referencia no existe, la prueba la
escribe y se marca como omitida: la autora la aprueba frente a `specs/002-mvp-arnes/ui/maquetas/` antes del commit.
Para regenerarlas tras un cambio de diseño aprobado: `ARNES_ACTUALIZAR_REFERENCIAS=1 uv run pytest -m e2e`.
"""

import os
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from .conftest import COMPLETED

pytestmark = pytest.mark.e2e

SNAPSHOTS = Path(__file__).parent / "snapshots"
OUT = Path(__file__).parent / "salida"  # capturas y diferencias de la última ejecución (ignoradas por git)
CHANNEL_TOLERANCE = 16  # diferencia por canal que se considera ruido de antialiasing
MAX_DIFF_RATIO = 0.001  # fracción máxima de píxeles distintos


def first_with_error(dialogues):
    return next(d for d in dialogues if any(i >= 1 and (d.index + i) % 3 == 0 for i in range(d.n_turns)))


def screens(dialogues) -> dict[str, str]:
    d = first_with_error(dialogues)
    return {
        "f1-ejecuciones": "/",
        "f2-detalle": f"/runs/{COMPLETED}",
        "f3-dialogo": f"/runs/{COMPLETED}/dialogues/{d.index}",
        "f4-nueva": "/new?model=simulado",
        "componentes": "/_componentes",
    }


def diff_ratio(a: Image.Image, b: Image.Image) -> tuple[float, Image.Image]:
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    mask = diff.convert("L").point(lambda v: 255 if v > CHANNEL_TOLERANCE else 0)
    changed = sum(1 for v in mask.getdata() if v)
    return changed / (a.width * a.height), mask


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("name", ["f1-ejecuciones", "f2-detalle", "f3-dialogo", "f4-nueva", "componentes"])
def test_captura(page, seeded, name, theme):
    page.emulate_media(color_scheme=theme, reduced_motion="reduce")
    page.goto(seeded["url"] + screens(seeded["dialogues"])[name])
    if name == "f4-nueva":
        page.locator("#ar-cost").get_by_text("USD").first.wait_for()
    page.wait_for_load_state("networkidle")
    page.evaluate("document.fonts.ready")

    OUT.mkdir(exist_ok=True)
    current = OUT / f"{name}-{theme}.png"
    page.screenshot(path=current, full_page=True, animations="disabled", caret="hide")
    reference = SNAPSHOTS / f"{name}-{theme}.png"
    if not reference.exists() or os.environ.get("ARNES_ACTUALIZAR_REFERENCIAS") == "1":
        SNAPSHOTS.mkdir(exist_ok=True)
        reference.write_bytes(current.read_bytes())
        pytest.skip(f"referencia nueva {reference.name}: pendiente de aprobación de la autora")

    got, want = Image.open(current), Image.open(reference)
    assert got.size == want.size, f"{name}-{theme}: tamaño {got.size} ≠ referencia {want.size}"
    ratio, mask = diff_ratio(got, want)
    if ratio > MAX_DIFF_RATIO:
        mask.save(OUT / f"{name}-{theme}.diff.png")
    assert ratio <= MAX_DIFF_RATIO, f"{name}-{theme}: {ratio:.4%} de píxeles distintos (ver tests/e2e/salida/)"
