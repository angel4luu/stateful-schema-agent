"""Ni el registro, ni los resultados, ni la salida contienen la clave; `resultados/` no tiene rutas locales
(T057: FR-014, FR-015, FR-020). Las respuestas de la interfaz se comprueban en
tests/integration/test_ui_routes.py::test_no_response_contains_the_key."""

from pathlib import Path

from ._cli_run import ARTEFACTO, cli_run

SECRET = "AIzaClaveFicticiaDePrueba-0123456789"


def all_text(folder: Path) -> list[tuple[Path, str]]:
    return [(p, p.read_text(encoding="utf-8", errors="replace")) for p in folder.rglob("*") if p.is_file()]


def test_ni_registro_ni_resultados_contienen_la_clave(tmp_path, sparc_root):
    runs, res, output = cli_run(tmp_path, SECRET)
    assert SECRET not in output
    for path, text in all_text(runs) + all_text(res):
        assert SECRET not in text, path
    for path, text in all_text(res / "20261130-120000_P_train_s2026"):
        for local in (str(tmp_path), str(ARTEFACTO), str(Path.home())):
            assert local not in text, f"ruta local en {path}"


def test_resultados_versionados_sin_rutas_locales():
    for path, text in all_text(ARTEFACTO / "resultados"):
        if "__pycache__" in path.parts:  # caché de Python, ignorada por git: guarda la ruta de cada script
            continue
        assert str(Path.home()) not in text and str(ARTEFACTO) not in text, path
