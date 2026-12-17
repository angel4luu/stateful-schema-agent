import pytest


@pytest.mark.e2e
def test_navegador_disponible(page):
    page.set_content("<title>arnes</title>")
    assert page.title() == "arnes"
