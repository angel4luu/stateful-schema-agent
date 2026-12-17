"""Curva por grupo de turno como SVG en línea, generada en el servidor (R10, T049)."""

from __future__ import annotations

from html import escape

from schema_agent.models import TURN_GROUPS
from schema_agent.ui import fmt

W, H = 520, 220
X0, X1 = 40, 510
Y_TOP, Y_BASE = 20, 195  # 100 % y 0 %
X_SLOTS = {"1": 80, "2": 185, "3": 290, "4": 395, ">4": 495}
LABELS = {"1": "1", "2": "2", "3": "3", "4": "4", ">4": "&gt; 4"}


def y_of(pct: float) -> float:
    """Una sola escala 0–100 % para QM y EX."""
    pct = max(0.0, min(100.0, pct))
    return round(Y_BASE - pct / 100 * (Y_BASE - Y_TOP), 1)


def points(by_turn_group: dict, metric: str) -> list[tuple[int, float]]:
    return [
        (X_SLOTS[g], y_of(by_turn_group[g][metric]["pct"]))
        for g in TURN_GROUPS
        if g in by_turn_group and by_turn_group[g]["n_turns"]
    ]


def turn_curve_svg(by_turn_group: dict) -> str:
    qm, ex = points(by_turn_group, "qm"), points(by_turn_group, "ex")
    desc = "; ".join(
        f"turno {g}: QM {fmt.pct(by_turn_group[g]['qm']['pct'])}, EX {fmt.pct(by_turn_group[g]['ex']['pct'])}"
        for g in TURN_GROUPS
        if g in by_turn_group and by_turn_group[g]["n_turns"]
    )
    grid = "".join(
        f'<line x1="{X0}" y1="{y_of(p)}" x2="{X1}" y2="{y_of(p)}"{' stroke="var(--line-strong)"' if p == 0 else ""}></line>'  # noqa: E501
        for p in (100, 75, 50, 25, 0)
    )
    yl = "".join(f'<text x="32" y="{y_of(p) + 4}">{p}</text>' for p in (100, 75, 50, 25))
    xl = "".join(f'<text x="{x}" y="214">{LABELS[g]}</text>' for g, x in X_SLOTS.items())

    def poly(pts, attrs):
        return (
            f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" {attrs}></polyline>' if pts else ""
        )

    dots = "".join(f'<circle cx="{x}" cy="{y}" r="3.5"></circle>' for x, y in qm)
    return (
        f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="QM y EX por grupo de turno: {escape(desc)}">'
        f'<g stroke="var(--line)" stroke-width="1">{grid}</g>'
        f'<g fill="currentColor" font-size="10" font-family="IBM Plex Mono, monospace" text-anchor="end">{yl}</g>'
        f'<g fill="currentColor" font-size="11" font-family="Hanken Grotesk, sans-serif" text-anchor="middle">{xl}</g>'
        + poly(ex, 'stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="5 4"')
        + poly(qm, 'stroke="var(--accent)" stroke-width="2"')
        + f'<g fill="var(--bg)" stroke="var(--accent)" stroke-width="1.5">{dots}</g></svg>'
    )
