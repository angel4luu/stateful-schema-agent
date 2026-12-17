"""Bloqueo de ejecución `runs/.lock` (FR-018, RunLock): una sola ejecución a la vez, la lance la CLI o la interfaz."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from schema_agent.paths import RUNS
from schema_agent.runlog.store import RunStore, atomic_write, list_runs, now_iso


class LockBusy(Exception):
    def __init__(self, lock: RunLock):
        super().__init__(f"ya hay una ejecución en curso: {lock.run_id} (pid {lock.pid})")
        self.lock = lock


@dataclass
class RunLock:
    run_id: str
    pid: int
    started_at: str


def lock_path(runs_dir: Path = RUNS) -> Path:
    return runs_dir / ".lock"


def pid_alive(pid: int) -> bool:
    """True si el proceso existe y no es un zombi."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    stat = Path(f"/proc/{pid}/stat")
    if stat.exists():
        try:
            return stat.read_text().rsplit(")", 1)[1].split()[0] != "Z"
        except (OSError, IndexError):
            return True
    return True


def read_lock(runs_dir: Path = RUNS) -> RunLock | None:
    try:
        return RunLock(**json.loads(lock_path(runs_dir).read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError, TypeError):
        return None


def write_lock(run_id: str, pid: int, runs_dir: Path = RUNS) -> RunLock:
    """Escribe (o reemplaza) el bloqueo; solo para quien ya lo tiene."""
    runs_dir.mkdir(parents=True, exist_ok=True)
    lock = RunLock(run_id=run_id, pid=pid, started_at=now_iso())
    atomic_write(lock_path(runs_dir), json.dumps(asdict(lock)))
    return lock


def _create_lock(run_id: str, pid: int, runs_dir: Path) -> RunLock:
    """Crea el bloqueo solo si no existe (`O_EXCL`): de dos lanzamientos simultáneos, solo uno lo obtiene."""
    runs_dir.mkdir(parents=True, exist_ok=True)
    lock = RunLock(run_id=run_id, pid=pid, started_at=now_iso())
    fd = os.open(lock_path(runs_dir), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(asdict(lock)))
        f.flush()
        os.fsync(f.fileno())
    return lock


def _mark_abandoned(run_id: str, runs_dir: Path) -> None:
    store = RunStore(run_id, runs_dir=runs_dir)
    if not store.exists():
        return
    run = store.read_run()
    if run.state == "running":
        run.transition("interrupted")
        store.write_run(run)
    elif run.state == "planned":
        run.transition("cancelled")
        store.write_run(run)


def active_lock(runs_dir: Path = RUNS) -> RunLock | None:
    """El bloqueo vigente; si su proceso ya no existe, lo retira y marca la ejecución como `interrupted`."""
    lock = read_lock(runs_dir)
    if lock is None:
        return None
    if pid_alive(lock.pid):
        return lock
    lock_path(runs_dir).unlink(missing_ok=True)
    _mark_abandoned(lock.run_id, runs_dir)
    return None


def acquire(run_id: str, runs_dir: Path = RUNS, pid: int | None = None) -> RunLock:
    """Toma el bloqueo si está libre. Si ya existe, solo lo admite cuando es de esta ejecución y lo tiene este
    proceso o el que lo lanzó (la interfaz lo crea antes de lanzar `arnes run`); un segundo proceso vivo sobre la
    misma ejecución recibe LockBusy."""
    pid = pid or os.getpid()
    lock = active_lock(runs_dir)
    if lock is None:
        try:
            return _create_lock(run_id, pid, runs_dir)
        except FileExistsError:
            lock = read_lock(runs_dir) or RunLock(run_id="?", pid=0, started_at="")
    if lock.run_id != run_id or lock.pid not in (os.getpid(), os.getppid()):
        raise LockBusy(lock)
    return write_lock(run_id, pid, runs_dir)


def release(run_id: str, runs_dir: Path = RUNS) -> None:
    lock = read_lock(runs_dir)
    if lock is not None and lock.run_id == run_id:
        lock_path(runs_dir).unlink(missing_ok=True)


def reconcile(runs_dir: Path = RUNS) -> None:
    """Ejecuciones `running` o `planned` sin bloqueo vigente quedaron abandonadas (proceso terminado)."""
    lock = active_lock(runs_dir)
    for run in list_runs(runs_dir):
        if run.state in ("running", "planned") and (lock is None or lock.run_id != run.run_id):
            _mark_abandoned(run.run_id, runs_dir)
