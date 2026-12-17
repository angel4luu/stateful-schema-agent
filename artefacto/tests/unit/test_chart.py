"""Curva por grupo de turno en SVG (T049, R10): una sola escala 0–100 % para QM y EX."""

import re

from schema_agent.ui.chart import Y_BASE, Y_TOP, points, turn_curve_svg, y_of


def groups(**kv):
    base = {g: {"qm": {"pct": 0.0}, "ex": {"pct": 0.0}, "n_turns": 0} for g in ("1", "2", "3", "4", ">4")}
    for g, (qm, ex, n) in kv.items():
        base[g.replace("g", "").replace("more4", ">4")] = {"qm": {"pct": qm}, "ex": {"pct": ex}, "n_turns": n}
    return base


def test_single_scale_for_qm_and_ex():
    assert y_of(100) == Y_TOP and y_of(0) == Y_BASE
    g = groups(g1=(50.0, 50.0, 10), g2=(25.0, 75.0, 10))
    qm, ex = dict(points(g, "qm")), dict(points(g, "ex"))
    assert qm[80] == ex[80] == y_of(50)  # mismo porcentaje → misma altura en las dos series
    assert ex[185] < qm[185]  # más porcentaje → más arriba


def test_groups_without_turns_have_no_point():
    g = groups(g1=(80.0, 90.0, 20), g2=(60.0, 70.0, 20))
    assert [x for x, _ in points(g, "qm")] == [80, 185]


def test_svg_has_labels_dashed_ex_and_accessible_description():
    svg = turn_curve_svg(groups(g1=(80.0, 90.0, 20), g2=(60.0, 70.0, 20)))
    assert svg.startswith("<svg") and 'role="img"' in svg
    assert "turno 1: QM 80,0 %, EX 90,0 %" in svg
    assert 'stroke-dasharray="5 4"' in svg and 'stroke="var(--accent)"' in svg
    assert all(f">{t}</text>" in svg for t in ("1", "2", "3", "4", "&gt; 4"))
    assert len(re.findall(r"<circle", svg)) == 2
