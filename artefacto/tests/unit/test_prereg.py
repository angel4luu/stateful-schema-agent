"""Registro previo en `arnes run --prereg` (T039; FR-014, R11, SC-004)."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

from schema_agent.harness.runner import PreregError, check_prereg, new_run, resume_mismatches
from schema_agent.llm.fake import FakeClient


def git(repo: Path, *args: str) -> str:
    cmd = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.org", *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "preregistro.md").write_text("# Registro previo\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "registro previo")
    return tmp_path


class TestCheckPrereg:
    def test_committed_file_gives_path_hash_and_commit(self, repo: Path) -> None:
        path = repo / "specs" / "preregistro.md"
        ref = check_prereg(path, repo)
        assert ref == {
            "path": "specs/preregistro.md",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "commit": git(repo, "log", "-1", "--format=%H", "--", "specs/preregistro.md"),
        }

    def test_uncommitted_changes_rejected(self, repo: Path) -> None:
        path = repo / "specs" / "preregistro.md"
        path.write_text("# Registro previo\ncambio\n", encoding="utf-8")
        with pytest.raises(PreregError, match="sin commit"):
            check_prereg(path, repo)

    def test_staged_but_uncommitted_rejected(self, repo: Path) -> None:
        path = repo / "specs" / "preregistro.md"
        path.write_text("otro\n", encoding="utf-8")
        git(repo, "add", "specs/preregistro.md")
        with pytest.raises(PreregError, match="sin commit"):
            check_prereg(path, repo)

    def test_untracked_rejected(self, repo: Path) -> None:
        path = repo / "specs" / "nuevo.md"
        path.write_text("x\n", encoding="utf-8")
        with pytest.raises(PreregError, match="versionado"):
            check_prereg(path, repo)

    def test_missing_rejected(self, repo: Path) -> None:
        with pytest.raises(PreregError, match="no existe"):
            check_prereg(repo / "specs" / "falta.md", repo)


class TestRunRecord:
    def test_new_run_stores_reference_and_resume_requires_it(self) -> None:
        from schema_agent.configs.p import ConfigP

        client = FakeClient(model="simulado")
        config = ConfigP(client=client)
        ref = {"path": "specs/preregistro.md", "sha256": "a" * 64, "commit": "c" * 40}
        run = new_run("x", config, client, {"path": "m", "sha256": "s"}, 1.0, prereg=ref)
        assert run.prereg == ref
        assert run.to_dict()["prereg"] == ref
        assert resume_mismatches(run, config, client, "s", prereg=ref) == []
        assert any("registro previo" in m for m in resume_mismatches(run, config, client, "s", prereg={}))


def test_cli_rejects_before_any_model_call(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from schema_agent import cli
    from schema_agent.paths import ARTEFACTO, RUNS

    before = set(RUNS.iterdir()) if RUNS.exists() else set()
    untracked = tmp_path / "preregistro.md"
    untracked.write_text("x\n", encoding="utf-8")
    sample = ARTEFACTO / "resultados" / "muestras" / "s2_tuning_s2026_n60.json"
    code = cli.main(
        [
            "run",
            "--config",
            "A0",
            "--sample",
            str(sample),
            "--model",
            "simulado",
            "--budget-usd",
            "1",
            "--yes",
            "--prereg",
            str(untracked),
        ]
    )
    assert code == 2
    assert "registro previo" in capsys.readouterr().err
    assert (set(RUNS.iterdir()) if RUNS.exists() else set()) == before  # ninguna ejecución creada
