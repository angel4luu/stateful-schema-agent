# Arnés · Malva gris

Sistema de diseño de la interfaz web local del arnés de evaluación multiturno (tesis, Hito 2, feature `002-mvp-arnes`, US4). Recoge las decisiones de las maquetas 15b.3: estructura **R4** (contenido centrado) y paleta **Malva gris** sobre fondo blanco. Lo consumen las plantillas Jinja + HTMX de `artefacto/src/schema_agent/ui/`; no hay React ni JavaScript propio de componentes.

## Principios

- **Blanco y líneas, no tarjetas.** El fondo es `bg` (blanco puro). Los grupos se separan con líneas de 1 px (`line`, `line-strong`), nunca con sombras, rellenos o esquinas redondeadas. Solo dos superficies tintadas (`tint`): el panel de coste y el pie.
- **El malva es un subtono.** `accent` aparece solo en detalles: etiqueta, pestaña activa, punto «en curso», flechas ↗, números de paso, curva QM y el botón «Lanzar ejecución» cuando está activo. Nunca como fondo grande.
- **Contenido centrado.** Una columna de `content-max` (900 px) centrada; cabecera con la marca en el centro y navegación repartida con puntos.
- **El dato manda.** Identificadores, bases y cifras en `mono`; las cifras salen de scripts del arnés, nunca escritas a mano. En maquetas, los valores van entre corchetes o se marcan como ejemplo.
- **Estado con forma y color.** Todo estado lleva texto o símbolo además de color: punto + texto, ✓/✗, línea izquierda en turnos fallidos.

## Estructura de las pantallas

| Pantalla | Titular | Contenido |
|---|---|---|
| Ejecuciones (`/`) | `ar-hero--grid ar-hero--lg` con etiqueta y «Nueva ejecución ↗» | `Pestanas` + lista de `FilaEjecucion` |
| Detalle (`/runs/{id}`) | `ar-hero` sin cuadrícula; id en `ar-hero-id` | avance o reanudación · `Cifras` (4) · curva por turno + tabla de grupos · tabla de diálogos con `Estado` |
| Diálogo (`/runs/{id}/dialogues/{i}`) | `ar-hero` sin cuadrícula; anterior / siguiente | turnos con número, pregunta, QM/EX y `DiffSql` |
| Nueva ejecución (`/new`) | `ar-hero--grid` | dos pasos numerados con `Campo` · panel `tint` de coste estimado · `Boton` principal |

Todas llevan `Cabecera` arriba y `Pie` abajo.

## Color

| Token | Uso |
|---|---|
| `bg` | Fondo de toda pantalla. |
| `tint` | Panel de coste, pie, bloques de SQL. |
| `grid` | Cuadrícula del titular (solo Ejecuciones y Nueva). |
| `line` / `line-strong` | Separadores finos / cierres de tabla y banda de cifras. |
| `line-control` | Borde de botones y campos (3:1). |
| `ink` / `muted` | Texto principal / secundario. |
| `accent` / `on-accent` | Malva gris para detalles / texto sobre malva. |
| `ok` / `bad` / `warn` (+ `-soft`) | Acierto (azul) / fallo (naranja) / detenida por límite (ocre). |

Contraste verificado (claro): `ink` 17,3:1, `muted` 4,9:1, `accent` 5,1:1 sobre `bg` y 4,8:1 sobre `tint`, `bad` sobre `bad-soft` 4,6:1, `line-control` 3,3:1. En oscuro todos superan 7:1 salvo líneas. ok y bad se distinguen por luminosidad, no solo por tono.

## Tipografía

**Hanken Grotesk** (texto y titulares) y **IBM Plex Mono** (datos). Las vistas previas las cargan de Google Fonts; la aplicación las sirve como archivos locales (`ui/static/fonts/`, licencia OFL) para funcionar sin red. Los titulares van en mayúsculas, peso 500 y tracking negativo; los rótulos (`label`) en mayúsculas a 12 px con tracking 0,08 em. El texto corrido no supera 54 caracteres de ancho.

## Espaciado, líneas y formas

Escala `space-1`…`space-7` (4–48 px). Todo es recto (`radius-none`) salvo la etiqueta, los puntos de estado y el selector en modo píldoras (`radius-pill`). Todas las líneas miden 1 px (`hairline`); las únicas de 2 px son la barra de avance y la línea izquierda de un turno fallido.

## Iconografía y marca

No hay set de iconos: solo los glifos ↗ (abrir / ir), ← → (anterior / siguiente) y ✓ ✗ (acierto / fallo), siempre con texto al lado o `title`. El logo es provisional: un círculo discontinuo en `accent` de 18 px junto a la palabra «ARNÉS»; se sustituirá por el de la solución cuando exista.

## Redacción

Interfaz en español, impersonal y breve: «Nueva ejecución», «Lanzar ejecución», «Detenida por límite de coste». Los errores dicen qué pasó y cómo seguir («Reanudar continúa en el turno siguiente, sin repetir llamadas»). Términos técnicos en inglés solo cuando son nombres propios del dominio (SParC, IM, QM, EX).

## Consumo

1. Copiar las variables de `tokens.css` y `components/bundle.css` a `artefacto/src/schema_agent/ui/static/arnes.css`.
2. Poner `class="ar"` en `<body>` y `data-theme="light"` o `"dark"` en `<html>`.
3. Usar las clases `ar-*` de cada componente en parciales Jinja (`ui/templates/componentes/`). La página `/_componentes` reproduce estas vistas previas para las pruebas e2e con Playwright.

## Qué evitar

- Cuadrícula en Detalle o Diálogo.
- Tarjetas, sombras, degradados o esquinas redondeadas en bloques.
- Malva como relleno de secciones o en texto largo.
- Rojo/verde para acierto/fallo.
- Cifras escritas a mano en plantillas.
