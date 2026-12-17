"""Accesibilidad de las cuatro pantallas en tema claro y oscuro (T064): contraste del texto (WCAG 2.2 AA),
nombre accesible de cada campo y foco visible en cada parada del tabulador, según
`specs/002-mvp-arnes/ui/sistema-diseno/README.md`. Las cifras se miden en el navegador, no a ojo."""

import pytest

from .test_visual import screens

pytestmark = pytest.mark.e2e

SCREENS = ["f1-ejecuciones", "f2-detalle", "f3-dialogo", "f4-nueva"]

# Contraste de cada nodo de texto visible frente a su fondo efectivo (texto HTML y SVG). Se omiten los controles
# desactivados (exentos en WCAG 1.4.3). Umbral: 4,5:1; 3:1 para texto grande (≥ 24 px, o ≥ 18,66 px en negrita).
CONTRAST_JS = r"""
() => {
  const parse = c => { const m = c.match(/[\d.]+/g).map(Number); return {r: m[0], g: m[1], b: m[2], a: m.length > 3 ? m[3] : 1}; };
  const over = (f, b) => ({r: f.r*f.a + b.r*(1-f.a), g: f.g*f.a + b.g*(1-f.a), b: f.b*f.a + b.b*(1-f.a), a: 1});
  const lum = c => { const ch = v => { v /= 255; return v <= 0.03928 ? v/12.92 : ((v+0.055)/1.055)**2.4; };
                     return 0.2126*ch(c.r) + 0.7152*ch(c.g) + 0.0722*ch(c.b); };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const bgOf = el => { const layers = [];
    for (let e = el; e; e = e.parentElement) { const c = parse(getComputedStyle(e).backgroundColor);
      if (c.a > 0) { layers.push(c); if (c.a >= 1) break; } }
    let bg = {r: 255, g: 255, b: 255, a: 1}; for (const l of layers.reverse()) bg = over(l, bg); return bg; };
  const out = []; const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement; if (!n.textContent.trim() || !el || seen.has(el)) continue; seen.add(el);
    const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    if (!r.width || !r.height || s.visibility === "hidden" || s.display === "none") continue;
    if (el.closest("[disabled],[aria-disabled='true'],.is-disabled")) continue;
    const isSvg = el instanceof SVGElement;
    const fg = over(parse(isSvg ? s.fill : s.color), bgOf(isSvg ? el.ownerSVGElement : el));
    const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight) >= 700;
    const need = (size >= 24 || (size >= 18.66 && bold)) ? 3 : 4.5;
    const got = ratio(fg, bgOf(isSvg ? el.ownerSVGElement : el));
    if (got < need) out.push({text: n.textContent.trim().slice(0, 40), tag: el.tagName.toLowerCase(),
                              cls: String(el.className.baseVal ?? el.className), ratio: +got.toFixed(2), need});
  }
  return out;
}
"""  # noqa: E501

# Campos sin nombre accesible (etiqueta asociada, aria-label o aria-labelledby).
LABELS_JS = r"""
() => [...document.querySelectorAll("input:not([type=hidden]),select,textarea")]
  .filter(e => !(e.labels && e.labels.length) && !e.getAttribute("aria-label") && !e.getAttribute("aria-labelledby"))
  .map(e => e.outerHTML.slice(0, 80))
"""

# Indicador de foco del elemento activo: contorno visible o cambio del borde, con contraste ≥ 3:1 (WCAG 1.4.11).
FOCUS_JS = r"""
() => {
  const el = document.activeElement; if (!el || el === document.body) return null;
  const parse = c => { const m = c.match(/[\d.]+/g).map(Number); return {r: m[0], g: m[1], b: m[2]}; };
  const lum = c => { const ch = v => { v /= 255; return v <= 0.03928 ? v/12.92 : ((v+0.055)/1.055)**2.4; };
                     return 0.2126*ch(c.r) + 0.7152*ch(c.g) + 0.0722*ch(c.b); };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const bg = parse(getComputedStyle(document.body).backgroundColor);
  const s = getComputedStyle(el);
  const name = el.tagName.toLowerCase() + " " + (el.textContent || el.name || el.id || "").trim().slice(0, 30);
  const field = el.matches("input,select,textarea");
  if (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0)
    return {name, field, kind: "outline", ratio: +ratio(parse(s.outlineColor), bg).toFixed(2)};
  const bw = parseFloat(s.borderBottomWidth);
  if (bw > 0) return {name, field, kind: "border", ratio: +ratio(parse(s.borderBottomColor), bg).toFixed(2)};
  return {name, field, kind: "none", ratio: 0};
}
"""


def _open(page, seeded, name, theme):
    page.emulate_media(color_scheme=theme, reduced_motion="reduce")
    page.goto(seeded["url"] + screens(seeded["dialogues"])[name])
    if name == "f4-nueva":
        page.locator("#ar-cost").get_by_text("USD").first.wait_for()
    page.wait_for_load_state("networkidle")


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("name", SCREENS)
def test_contraste_del_texto(page, seeded, name, theme):
    _open(page, seeded, name, theme)
    assert page.evaluate(CONTRAST_JS) == []


def test_marcas_con_texto_alternativo(page, seeded):
    _open(page, seeded, "f2-detalle", "light")
    labels = page.locator(".ar-mark").evaluate_all("els => els.map(e => e.getAttribute('aria-label') || '')")
    assert labels and all(labels) and not any("True" in x or "False" in x for x in labels)


@pytest.mark.parametrize("name", SCREENS)
def test_campos_con_nombre_accesible(page, seeded, name):
    _open(page, seeded, name, "light")
    assert page.evaluate(LABELS_JS) == []


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("name", SCREENS)
def test_foco_visible_en_cada_parada(page, seeded, name, theme):
    _open(page, seeded, name, theme)
    seen, bad = [], []
    for _ in range(60):  # recorre el orden del tabulador hasta volver al principio
        page.keyboard.press("Tab")
        f = page.evaluate(FOCUS_JS)
        if f is None or (seen and f["name"] == seen[0]["name"]):
            break
        seen.append(f)
        # un campo necesita el contorno: el cambio de color de su línea de 1 px no basta (1,53:1 en tema claro)
        if f["kind"] == "none" or f["ratio"] < 3 or (f["field"] and f["kind"] != "outline"):
            bad.append(f)
    assert seen, "ninguna parada del tabulador"
    assert bad == []
