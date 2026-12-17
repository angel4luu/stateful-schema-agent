# Implementation Plan: Prueba de concepto del estado explícito del esquema, con compuerta

**Branch**: `003-mvp-estado` (sin rama git; constitución, «Sin ramas por *feature*») | **Date**: 2026-12-01 |
**Spec**: [spec.md](spec.md)

**Input**: Especificación aclarada de `specs/003-mvp-estado/spec.md` (sesión de aclaración del 2026-12-01).

## Summary

Se añaden al arnés de S1 cuatro configuraciones de una sola llamada (A0, B1-min, B2-min, C-min) y dos paquetes
deterministas orientados a objetos (R14): `state/` (extracción de elementos con `sqlglot`, estado y transiciones de 001,
representación) y `context/` (vistas del esquema y restricción por tablas con candidatos léxicos), independientes de las
configuraciones para que S4 los reutilice. El
estado de cada turno se recalcula desde el historial predicho que el arnés ya entrega, lo que hace trivial la
reanudación. Se añaden los grupos de bases y las muestras de ajuste y confirmación, los parámetros del ajuste en un
archivo con huella, el registro previo comprobado por el arnés y un análisis de la compuerta (`arnes gate`) que calcula
G1–G4 y los secundarios desde los registros, con *bootstrap* pareado por diálogo. Al cerrar, `cifras_s2.py` genera las
macros de §4.3. Detalle de las decisiones en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`uv`), como S1.

**Primary Dependencies**: las de S1 más `sqlglot` (MIT; R1); en desarrollo, `ruff` y `mypy` (R14). Sin dependencias nuevas para la estadística (*bootstrap*
con la biblioteca estándar y `random.Random` con semilla).

**Storage**: archivos, como S1. Nuevos: `config/estado.toml` (parámetros del ajuste), `resultados/muestras/s2_*.json`
(grupos y muestras), `resultados/compuerta/<id>/` (informe de la compuerta, versionado),
`specs/003-mvp-estado/preregistro.md`.

**Testing**: `pytest`. Unitarias: extracción de elementos (casos de SParC con alias, subconsultas, `UNION`, comillas
dobles), transiciones (añadir, conservar, envejecer, retirar, reinicio, no analizable; reproducibilidad), representación
(B1-min y B2-min con los mismos campos salvo origen y edad), restricción (estado, vecinas, candidatas, respaldo, turno
1), grupos y muestras (disjuntos, reproducibles), estadística (*bootstrap* con datos sintéticos conocidos, potencia),
G1. Integración: las cuatro configuraciones de extremo a extremo con el modelo simulado; reanudación a mitad de diálogo
con estado idéntico (FR-021); `arnes gate` sobre registros simulados; analizador ≥ 99 % de las referencias de *train*
(SC-002). E2E: pestañas de la interfaz desde el registro (FR-020).

**Target Platform**: Linux (portátil de la autora), sin GPU (D-A1).

**Project Type**: CLI + interfaz web local (las de S1).

**Performance Goals**: ninguna; reconstruir el estado y el subesquema no debe pesar frente a la llamada al modelo.

**Constraints**: el *prompt* de P v2 no cambia (A0 lo contiene literalmente); historial predicho; estado solo desde
SQL predicho; límite en USD por ejecución; ningún uso de SParC dev; parámetros fijos salvo en las iteraciones de ajuste
anotadas.

**Scale/Scope**: ajuste 60 diálogos (≈ 200 turnos); confirmación ≥ 200 diálogos (n del registro previo); 4
configuraciones × 2 modelos en la confirmación.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio o regla | Comprobación | Estado |
|---|---|---|
| I. D-A1 | Solo API y componentes deterministas; nada se entrena | ✅ |
| I. D-A2 | Solo SParC *train*; el guion del *benchmark* presenta las preguntas | ✅ |
| I. D-A3 | A0–C-min son configuraciones de validación de una sola llamada, no el agente (como P en S1); los módulos de estado se construyen con entradas y salidas declaradas para exponerse como herramientas en S4 (FR-009; 001/FR-006 aplazado) | ✅ justificado |
| II. Tipos de requisito | Cada FR de la especificación lleva tipo; las decisiones del plan son «Ingeniería» en research.md | ✅ |
| III. Evaluación reproducible | Historial predicho; QM, IM, EX oficiales por grupo de turno; coste; registro; compuerta fijada en un registro previo versionado antes de la confirmación y comprobado por el arnés (R11) | ✅ |
| IV. Sin eficacia sin ablación | Cadena A0 → B1-min → B2-min → C-min con un paso por configuración; resultados como validación de concepto en *train*, sin afirmaciones de eficacia (FR-019) | ✅ |
| V. Integridad de cifras | Informe de la compuerta y macros de §4.3 generados por *script*; las cifras de research.md se vuelven a producir por *script* antes de citarse | ✅ |
| Datos y licencias | SParC CC BY-SA 4.0; `sqlglot` MIT | ✅ |
| Dependencias | Estimación antes de cada ejecución real; límite fijado por la autora | ✅ |
| Commits | Un commit por tarea en `artefacto/`; además, cada iteración de ajuste y el registro previo en commits propios antes de su ejecución (SC-004) | ✅ |

**Re-check tras la fase 1:** sin cambios (también tras R14, diseño orientado a objetos). El diseño no introduce entrenamiento, usuarios ni afirmaciones de eficacia;
el campo `details` de `ConfigOutput` y los atributos de catálogo amplían los modelos de S1 sin cambiar su
comportamiento. Puerta superada.

## Project Structure

### Documentation (this feature)

```text
specs/003-mvp-estado/
├── spec.md
├── plan.md              # este archivo
├── research.md          # fase 0 + registro de ajuste
├── data-model.md        # fase 1
├── quickstart.md        # fase 1
├── contracts/
│   ├── estado.md        # API del paquete state/ (reutilizable en S4)
│   ├── configuracion.md # A0, B1-min, B2-min, C-min sobre la interfaz común de S1
│   └── cli.md           # órdenes nuevas o ampliadas
├── preregistro.md       # se crea al congelar (antes de la confirmación)
├── checklists/requirements.md
└── tasks.md             # speckit-tasks
```

### Source Code (repository root: `artefacto/`)

```text
artefacto/
├── config/
│   └── estado.toml                 # NUEVO: θ, representación, instrucción, d, K, respaldo (con huella)
├── src/schema_agent/
│   ├── data/
│   │   ├── schema.py               # DbSchema (sustituye a SchemaDDL, conserva .ddl); único módulo de esquema
│   │   └── groups.py               # NUEVO: grupos de bases y muestras por grupo
│   ├── state/                      # NUEVO: el estado, sin dependencias de context/ ni configs/ (FR-009)
│   │   ├── types.py                # StrEnum: Role, ItemKind, ParseStatus
│   │   ├── params.py               # StateParams (objeto de valor con huella)
│   │   ├── elements.py             # Elements, SqlElementExtractor (sqlglot)
│   │   ├── state.py                # StateItem, Trace, SchemaState, StateTracker, StateTimeline
│   │   └── render.py               # StateRenderer
│   ├── context/                    # NUEVO: qué esquema ve el modelo
│   │   ├── candidates.py           # CandidateSource (Protocol), LexicalCandidates
│   │   └── views.py                # SchemaView (Protocol), Full/ActiveFirst/RestrictedSchemaView, SchemaContext
│   ├── configs/
│   │   ├── base.py                 # + label, description, sprint; catalogue() con PLANNED (FR-020)
│   │   ├── a0.py                   # NUEVO: A0
│   │   ├── stateful.py             # NUEVO: ElementView (CarryOverView, MemoryView), StatefulConfig, B1Min, B2Min, CMin
│   │   └── prompts/a0.txt, estado.txt
│   ├── gate/                       # NUEVO
│   │   ├── stats.py                # PairedBootstrap, PowerCalculator (estadística pura)
│   │   ├── g1.py                   # MechanismCheck
│   │   ├── tuning.py               # TuningCriterion
│   │   └── report.py               # GateEvaluator → GateReport
│   ├── harness/runner.py           # + comprobación de --prereg y huella de parámetros en run.json
│   ├── models.py                   # + ConfigOutput.details
│   ├── ui/views.py                 # catálogo desde configs.base
│   └── cli.py                      # + groups, sample --group, parser-check, power, gate, tuning-criterion; run --prereg
├── tests/{unit,integration,e2e}/
└── resultados/{muestras,compuerta}/
analysis/src/tesis/cifras_s2.py     # NUEVO (cierre): macros de §4.3 desde resultados/compuerta/
latex/tesis/cifras_s2.tex           # generado
```

**Structure Decision**: mismo paquete `schema_agent`. El estado vive en `state/` y la selección del esquema en
`context/`, separados entre sí y de `configs/`, para que S4 los use desde las herramientas del agente sin depender de
las configuraciones de S2. `harness/` solo cambia para registrar el registro previo y la huella de parámetros; la
conducción del diálogo no cambia.

## Diseño del código

Orientación a objetos con núcleo inmutable (R14; decisión de la autora, 2026-12-01):

- **Objetos de valor inmutables** (`@dataclass(frozen=True, slots=True)`) para todo dato: `DbSchema`, `Elements`,
  `StateItem`, `SchemaState`, `Trace`, `StateParams`, `SchemaContext`, `RestrictedSchema`, `GateReport`. Sus métodos
  devuelven objetos nuevos; nada se modifica en el sitio (reproducibilidad, SC-001, y reanudación, FR-021).
- **Interfaces** con `typing.Protocol` donde hay o habrá varias implementaciones: `CandidateSource`, `SchemaView`,
  `ElementView` (y la `Configuration` abstracta de S1).
- **Estrategia** para lo que cambia entre configuraciones y **método plantilla** en `StatefulConfig.answer()` (vista de
  elementos → bloque → vista del esquema → *prompt* → una llamada → `details`). Cada subclase solo declara sus dos
  estrategias, de modo que la ablación de un paso se lee en el código:

  | Clase | Vista de elementos | Vista del esquema |
  |---|---|---|
  | `A0` | — | `FullSchemaView` |
  | `B1Min` | `CarryOverView` | `ActiveFirstSchemaView` |
  | `B2Min` | `MemoryView` | `ActiveFirstSchemaView` |
  | `CMin` | `MemoryView` | `RestrictedSchemaView(LexicalCandidates)` |

- **SOLID en la práctica:** una responsabilidad por clase y módulo; extensión sin modificación (S4 añade
  `EmbeddingCandidates` y herramientas sobre las mismas clases); dependencias inyectadas por constructor y creadas en
  una fábrica por configuración registrada; `state/` no importa de `context/`, `configs/` ni `gate/` (dependencias en
  un solo sentido: `data` ← `state` ← `context` ← `configs`; `gate` usa `state` y `context`).
- **Tipos y calidad:** anotaciones completas; `StrEnum` en lugar de cadenas mágicas; `ruff` (*lint* y formato) y
  `mypy --strict` en `state/`, `context/` y `gate/`, sin errores en cada tarea de código; código e identificadores en
  inglés y documentación en español (constitución).
- **Pruebas:** primero la prueba; una clase de prueba por clase de producción en `state/`, `context/` y `gate/`;
  dobles simples para aislar cada estrategia; pruebas de reproducibilidad por serialización.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Dependencia nueva (`sqlglot`) | El estado se construye con SQL predicho, que el analizador oficial rechaza en 9 de 66 turnos de S1 (R1) | `process_sql`: estado sin actualizar en ~1 de cada 7 turnos; analizador propio: coste y riesgo |
| Configuraciones de una sola llamada que no son el agente (D-A3) | La compuerta debe decidir antes de construir A (decisión de la autora, 2026-12-01) | Probar el estado directamente en A: retrasa la decisión hasta S4 y mezcla sus efectos con los del agente |
