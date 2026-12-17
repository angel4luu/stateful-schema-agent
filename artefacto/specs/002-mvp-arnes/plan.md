# Implementation Plan: MVP — arnés de evaluación multiturno con la configuración P

**Branch**: `002-mvp-arnes` (sin rama git; constitución, «Sin ramas por *feature*») | **Date**: 2026-11-25 |
**Spec**: [spec.md](spec.md)

**Input**: Especificación aclarada de `specs/002-mvp-arnes/spec.md` (sesión de aclaración del 2026-11-25).

## Summary

Se construye el arnés de evaluación multiturno que compartirán las seis configuraciones (P, R, A, B1, B2, C) y la
configuración P, y se ejecutan de extremo a extremo sobre 20 diálogos de SParC *train* (uno por base, semilla
registrada), más una interfaz web local mínima para revisar y lanzar ejecuciones (US4). El arnés es una herramienta
de línea de órdenes en Python que construye la entrada de cada turno con
historial predicho, llama a la configuración, ejecuta el SQL en la base SQLite, registra cada turno en un registro
reanudable y calcula QM, IM y EX con el código oficial de SParC (`test-suite-sql-eval`, Apache-2.0, fijado por
*commit*), por grupos de turno (1, 2, 3, 4, > 4). La configuración P hace una llamada a un modelo de Gemini por turno.
Antes de cada ejecución se estima el coste y la ejecución se detiene al alcanzar el límite en USD fijado al lanzarla.
La interfaz (FastAPI + Jinja + HTMX + CSS propio) lee los mismos registros y lanza las ejecuciones con la misma orden
`arnes run`; su aspecto sigue el flujo, las maquetas y el sistema de diseño aprobados en la fase 15b (R10).
Detalle de las decisiones en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (gestionado con `uv`, como `analysis/`).

**Primary Dependencies**: `google-genai` (SDK oficial de Gemini); `nltk` y `sqlparse` (requeridos por el código
oficial de evaluación); `sqlite3` de la biblioteca estándar; `pytest` para las pruebas. Interfaz: `fastapi`,
`uvicorn`, `jinja2`; HTMX copiado como archivo estático (sin Node); `pytest-playwright` para las pruebas de extremo a
extremo de la interfaz. Código oficial de evaluación
de SParC copiado en `artefacto/vendor/test_suite_sql_eval/` (Apache-2.0, *commit* `e97acc5`).

**Storage**: archivos. SParC en `datos_externos/sparc/extraido/sparc/` (solo lectura); registro por turno en JSONL en
`artefacto/runs/<id>/` (no versionado); resúmenes y muestras en `artefacto/resultados/` (versionados).

**Testing**: `pytest` con pruebas unitarias (muestra, construcción de la entrada, cálculo de coste, límite de coste,
reanudación) y de integración (comprobación con las consultas de referencia; recálculo desde el registro) usando un
modelo simulado, sin llamadas reales al proveedor; de extremo a extremo de la interfaz con Playwright (navegación,
cifras iguales al resumen, lanzamiento con límite, capturas comparadas con imágenes de referencia aprobadas por la autora frente a las maquetas de `ui/`).

**Target Platform**: Linux (portátil de la autora), sin GPU (D-A1).

**Project Type**: CLI (paquete Python con una orden `arnes`) + interfaz web local (`arnes ui`, solo `127.0.0.1`).

**Performance Goals**: no hay metas de rendimiento; la ejecución de P sobre la muestra (≈ 60 turnos) debe terminar sin
intervención manual (SC-007).

**Constraints**: temperatura 0 y parámetros de decodificación fijados (FR-012); límite de coste en USD por ejecución
(FR-010); límite de tiempo de 30 s por consulta SQL (FR-006); credenciales solo en `.env` (FR-014); ninguna llamada ya
registrada se repite al reanudar (FR-013).

**Scale/Scope**: 20 diálogos de *train* (20 bases); el arnés debe servir sin cambios para SParC dev (422 diálogos)
en el sprint S7.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio o regla | Comprobación | Estado |
|---|---|---|
| I. D-A1 (sin GPU ni entrenamiento) | Solo un modelo por API con *prompting*; nada se entrena | ✅ |
| I. D-A2 (sin usuarios reales) | Solo SParC; el guion del *benchmark* presenta las preguntas | ✅ |
| I. D-A3 (arquitectura de agentes) | P es una configuración de referencia de una sola llamada (001/FR-024), no el agente; el arnés y sus componentes deterministas (ejecución, métricas, registro) quedan detrás de interfaces que el agente expondrá como herramientas en S2 | ✅ |
| II. Tipos de requisito | Cada FR de la especificación lleva tipo; las decisiones del plan son de tipo «Ingeniería» y se registran en research.md | ✅ |
| III. Evaluación reproducible | Historial predicho en la entrada del turno; QM, IM y EX oficiales; resultados por grupo de turno; coste y registro completos; nada de hipótesis en este incremento | ✅ |
| IV. Sin afirmaciones de eficacia | Los resultados de P son una comprobación del arnés | ✅ |
| V. Integridad de cifras | Las cifras salen de los resúmenes que escribe el arnés; la tesis las tomará por *script* | ✅ |
| Datos y licencias | SParC: CC BY-SA 4.0 (página oficial); evaluación oficial: Apache-2.0; ninguno de los dos datos se versiona salvo el código de evaluación con su licencia | ✅ |
| Dependencias | Coste estimado antes de cada ejecución (FR-010) | ✅ |
| Commits («uno al final de cada fase del plan») | Contradice la regla de `CLAUDE.md` para el Hito 2 (un commit por tarea en `artefacto/`) | ✅ resuelto con la enmienda 2.1.0 (2026-11-25) |

**Enmienda propuesta (MINOR, 2.0.0 → 2.1.0).** Sustituir en «Restricciones adicionales y alcance» y en «Flujo de
trabajo y puertas de calidad» la regla de commits por: «En el Hito 2, un commit por tarea de Spec Kit en
`artefacto/`; los documentos vivos (`PLAN_FASES.md`, `README.md`, `latex/tesis/`) se actualizan en el commit que cierra
cada paso o sprint». Aprobada por la autora y aplicada el 2026-11-25.

**Re-check tras la fase 1:** sin cambios; el diseño (data-model, contratos) no introduce entrenamiento, usuarios ni
afirmaciones de eficacia. Puerta superada.

## Project Structure

### Documentation (this feature)

```text
specs/002-mvp-arnes/
├── spec.md
├── plan.md              # este archivo
├── research.md          # fase 0
├── data-model.md        # fase 1
├── quickstart.md        # fase 1
├── contracts/
│   ├── cli.md           # órdenes de la línea de órdenes
│   ├── ui.md            # rutas y pantallas de la interfaz local
│   └── configuracion.md # interfaz común de las configuraciones (FR-002)
├── checklists/requirements.md
└── tasks.md             # speckit-tasks (no lo crea este paso)
```

### Source Code (repository root: `artefacto/`)

```text
artefacto/
├── pyproject.toml              # proyecto uv; orden `arnes`
├── src/schema_agent/
│   ├── data/                   # carga de SParC, esquema CREATE TABLE, muestra
│   ├── harness/                # conducción del diálogo, entrada del turno, ejecución SQL, reanudación
│   ├── configs/                # interfaz común + P (R, A, B1, B2, C en sprints siguientes)
│   ├── llm/                    # cliente Gemini, conteo de tokens, precios, reintentos
│   ├── metrics/                # adaptador del código oficial; agregados por grupo de turno
│   ├── runlog/                 # registro JSONL por turno, metadatos, resumen
│   ├── ui/                     # interfaz local: app FastAPI, templates/ (Jinja + parciales HTMX),
│   │                           # static/ (arnes.css: tokens y componentes del sistema de diseño;
│   │                           #   fonts/ con licencia OFL; htmx.min.js)
│   └── cli.py
├── vendor/test_suite_sql_eval/ # código oficial (Apache-2.0, commit e97acc5) + LICENSE + PROCEDENCIA.md
├── config/precios.toml         # precio por millón de tokens, con fuente y fecha
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/                    # Playwright: recorridos de la interfaz y capturas
├── resultados/                 # versionado: muestras y resúmenes por ejecución
└── runs/                       # no versionado: registros completos por ejecución
```

**Structure Decision**: proyecto único (CLI) dentro de `artefacto/`, con un paquete `schema_agent` organizado por
responsabilidad. Las configuraciones de los sprints S2–S5 se añaden en `configs/` sin tocar `harness/` (FR-002). El
código y sus identificadores van en inglés (constitución); la documentación, en español.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Interfaz web además de la CLI | Decisión de la autora (US4): revisar errores turno a turno y lanzar con límite sin memorizar órdenes | Solo CLI: la revisión de diálogos en JSONL es lenta; Streamlit: impone su aspecto y anula el flujo de diseño; React: segundo lenguaje y cadena de compilación |
| Copia del código oficial de evaluación en `vendor/` | Las métricas deben ser las oficiales (FR-007) y reproducibles sin depender de la red | Reescribir QM/EX rompe la comparabilidad; descargarlo en cada ejecución no fija la versión |
