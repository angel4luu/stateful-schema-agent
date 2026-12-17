"""Formato de cifras en español para las plantillas (coma decimal, punto de miles)."""

from __future__ import annotations

from datetime import datetime


def pct(value: float | None, digits: int = 1) -> str:
    return "—" if value is None else f"{value:.{digits}f} %".replace(".", ",")


def signed(value: float, digits: int = 0) -> str:
    """Número con signo («−49», «+1,14»), con el signo menos tipográfico."""
    text = f"{abs(value):.{digits}f}"
    sign = "" if float(text) == 0 else "−" if value < 0 else "+"
    return sign + text.replace(".", ",")


def usd(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}".replace(".", ",")


def num(value: int | None) -> str:
    return "—" if value is None else f"{value:,}".replace(",", ".")


def when(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return iso
