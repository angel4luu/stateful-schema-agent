# Interfaz web local · maquetas y sistema de diseño (Fase 15b)

Resultado de las subfases 15b.2–15b.4 de la feature `002-mvp-arnes` (US4, FR-016–FR-021).

| Carpeta | Contenido |
|---|---|
| `maquetas/` | Las cuatro pantallas finales (estructura R4, paleta Malva gris): Ejecuciones, Detalle, Diálogo y Nueva ejecución. Son artboards del lienzo de diseño (`.dc.html`): necesitan el entorno del lienzo para mostrarse. |
| `sistema-diseno/` | Sistema de diseño «Arnés · Malva gris»: `README.md` (guía), `tokens.json`, `components/bundle.css` (clases `ar-*`) y una vista previa HTML con guía por componente. |

Decisiones de la autora (2026-11-25): flujo con pestañas por configuración; estructura R4 (contenido centrado); paleta Malva gris sobre fondo blanco; sin cuadrícula en Detalle y Diálogo.

El flujo de pantallas aprobado en 15b.2 consta en `spec.md` (aclaraciones y US4) y en `contracts/ui.md`.

En la implementación, `components/bundle.css` y las variables de `tokens.json` pasan a `src/schema_agent/ui/static/arnes.css`; los valores entre corchetes de las maquetas son ejemplos, no resultados.
