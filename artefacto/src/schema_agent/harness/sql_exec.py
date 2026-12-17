"""Ejecución de SQL en solo lectura con límite de tiempo (FR-006, R6)."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from schema_agent.models import MAX_ROWS, Execution

TIMEOUT_S = 30.0


def _cell(v):
    """Valores BLOB como texto hexadecimal SQL (x'..'), para que el turno pueda registrarse en JSON."""
    return f"x'{v.hex()}'" if isinstance(v, bytes) else v


def execute(db_file: Path | str, sql: str, timeout_s: float = TIMEOUT_S) -> Execution:
    start = time.monotonic()
    deadline = start + timeout_s
    timed_out = False

    def _progress() -> int:
        nonlocal timed_out
        if time.monotonic() > deadline:
            timed_out = True
            return 1  # interrumpe la consulta
        return 0

    try:
        conn = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
    except sqlite3.Error as e:
        return Execution(ok=False, error=f"{type(e).__name__}: {e}", elapsed_s=0.0)
    conn.text_factory = lambda b: b.decode("utf-8", errors="replace")
    conn.set_progress_handler(_progress, 10_000)
    try:
        cur = conn.execute(sql)
        rows = cur.fetchmany(MAX_ROWS)
        while cur.fetchmany(1000):  # agota el cursor para que el límite se aplique a toda la consulta
            pass
        return Execution(ok=True, rows=[[_cell(v) for v in r] for r in rows], elapsed_s=time.monotonic() - start)
    except (sqlite3.Error, sqlite3.Warning, ValueError) as e:
        msg = "tiempo límite superado" if timed_out else f"{type(e).__name__}: {e}"
        return Execution(ok=False, error=msg, elapsed_s=time.monotonic() - start, timed_out=timed_out)
    finally:
        conn.close()
