"""Genera `static/arnes.css` desde el sistema de diseño aprobado (T045, FR-021).

Fuentes: `specs/002-mvp-arnes/ui/sistema-diseno/tokens.json` (variables) y `components/bundle.css` (clases `ar-*`,
sin su `@import` de Google Fonts), más `pantallas.css` (disposición de las cuatro pantallas). Uso:
`uv run python -m schema_agent.ui.build_css`.
"""

from __future__ import annotations

import json
from pathlib import Path

from schema_agent.paths import ARTEFACTO

UI = Path(__file__).resolve().parent
SISTEMA = ARTEFACTO / "specs" / "002-mvp-arnes" / "ui" / "sistema-diseno"
OUT = UI / "static" / "arnes.css"

FONT_FACES = [
    ("Hanken Grotesk", 400, "hanken-grotesk-latin-400-normal.woff2"),
    ("Hanken Grotesk", 500, "hanken-grotesk-latin-500-normal.woff2"),
    ("Hanken Grotesk", 600, "hanken-grotesk-latin-600-normal.woff2"),
    ("IBM Plex Mono", 400, "ibm-plex-mono-latin-400-normal.woff2"),
    ("IBM Plex Mono", 500, "ibm-plex-mono-latin-500-normal.woff2"),
]


def build() -> str:
    tokens = json.loads((SISTEMA / "tokens.json").read_text(encoding="utf-8"))
    colors = tokens["color"]["tokens"]

    def block(theme: str) -> str:
        return "\n".join(f"  --{c['name']}: {c['value'][theme]};" for c in colors)

    other = [f"  --font-{k}: {v};" for k, v in tokens["type"]["families"].items()]
    for group in ("spacing", "radius", "layout"):
        other += [f"  --{t['name']}: {t['value']};" for t in tokens[group]["tokens"]]

    faces = "\n".join(
        f'@font-face {{ font-family: "{fam}"; font-style: normal; font-weight: {w}; font-display: swap; '
        f'src: url("fonts/{f}") format("woff2"); }}'
        for fam, w, f in FONT_FACES
    )
    bundle = "\n".join(
        line
        for line in (SISTEMA / "components" / "bundle.css").read_text(encoding="utf-8").splitlines()
        if not line.startswith("@import")
    )
    pantallas = (UI / "pantallas.css").read_text(encoding="utf-8")
    return f"""/* Arnés · Malva gris. GENERADO por schema_agent/ui/build_css.py desde tokens.json y bundle.css; no editar a mano. */
{faces}

:root {{
  color-scheme: light dark;
{block("light")}
{chr(10).join(other)}
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
{block("dark")}
  }}
}}
:root[data-theme="dark"] {{
{block("dark")}
}}
html, body {{ margin: 0; background: var(--bg); }}
*, *::before, *::after {{ box-sizing: border-box; }}

/* --- components/bundle.css --- */
{bundle}

/* --- pantallas.css --- */
{pantallas}"""  # noqa: E501


def main() -> None:
    OUT.write_text(build(), encoding="utf-8")
    print(f"escrito {OUT.relative_to(ARTEFACTO)}")


if __name__ == "__main__":
    main()
