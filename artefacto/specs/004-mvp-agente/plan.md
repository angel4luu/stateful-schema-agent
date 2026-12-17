# Implementation Plan: MVP-agente (diseño 2 × 2)

**Branch**: `004-mvp-agente` (sin rama git; constitución, «Sin ramas por *feature*») | **Date**: 2026-12-02 |
**Spec**: [spec.md](spec.md)

**Input**: Especificación aprobada de `specs/004-mvp-agente/spec.md` (sesión de aclaración del 2026-12-02).

## Summary

Se añaden dos configuraciones agénticas mínimas, A-min y A-min + estado, como un único envoltorio (`AgenticConfig`) que
compone una configuración de una llamada ya congelada en 003 (A0 o C-min) con un bucle fijo: generar → ejecutar en solo
lectura → como máximo una corrección ante error, tiempo agotado o resultado vacío → regla del SQL final. El bucle se
escribe una vez y las dos configuraciones difieren solo en la configuración envuelta. Un paquete nuevo `factorial/`
calcula, sin modelo, el informe 2 × 2 (efectos del agente, del estado dentro del agente y de la interacción con
*bootstrap* pareado por diálogo de los cuatro brazos), las estadísticas de corrección, la regla de rescate y, si se
activa, la compuerta G′ sobre el grupo de rescate. Se reutilizan sin cambios el arnés de 002, la evaluación oficial,
`state/`, `context/`, `gate/` y las muestras por grupo de 003. Detalle de las decisiones en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`uv`), como S1 y S2.

**Primary Dependencies**: las de S2 (`google-genai`, `sqlglot` ≥ 30.36.0) más `langgraph` (MIT; R12), versión fijada
en `uv.lock`; en desarrollo `pytest`, `ruff` y `mypy`.

**Storage**: archivos, como S2. Nuevos: `src/schema_agent/agentic/prompts/correccion.txt` (bloque de corrección, con
huella), `resultados/muestras/s2_tuning_s2026_n225.json` (muestra de estimación), `resultados/factorial/<id>/`
(informe 2 × 2, versionado), y, solo si se activa el rescate, `specs/004-mvp-agente/preregistro.md` y
`resultados/compuerta/<id>/`.

**Testing**: `pytest`. Unitarias: disparo de la corrección, regla del SQL final en cada rama (FR-004), construcción del
*prompt* de corrección, identidad de la ejecución, `ContrastBootstrap`, `RescueRule` y `RescueGate` en los bordes.
Integración: A-min y A-min + estado de extremo a extremo con el modelo simulado y un ejecutor simulado; reanudación con
corrección a mitad de diálogo; estado reconstruido desde el SQL final (FR-007, FR-008); `arnes factorial` sobre
registros simulados.

**Target Platform**: Linux (portátil de la autora), sin GPU (D-A1).

**Project Type**: CLI + interfaz web local (las de S1).

**Performance Goals**: ninguna; la ejecución interna y la corrección no deben pesar frente a la llamada al modelo.

**Constraints**: A0, C-min, sus *prompts*, `config/estado.toml`, `gate/` y la muestra de confirmación de 003, congelados;
historial predicho; un solo modelo (el principal de S2); límite en USD por ejecución fijado por la autora; ningún uso de
SParC dev; la instrucción de corrección se fija antes de la estimación (solo pruebas de humo, ≤ 5 diálogos fuera del
grupo de ajuste, FR-005).

**Scale/Scope**: estimación en el grupo de ajuste completo (225 diálogos; capacidad registrada 103 de ≥ 4 turnos y 122
de 3 turnos) con las cuatro configuraciones; rescate condicional en el grupo de rescate con n = 364 y las cuatro
configuraciones.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio o regla             | Comprobación                                                                                                              | Estado           |
|-------------------------------|---------------------------------------------------------------------------------------------------------------------------|------------------|
| I. D-A1                       | Solo API y componentes deterministas; nada se entrena                                                                     | ✅               |
| I. D-A2                       | Solo SParC *train*; el guion del *benchmark* presenta las preguntas                                                       | ✅               |
| I. D-A3                       | A-min es un agente de flujo fijo (ejecución como acción, una corrección); las herramientas de exploración quedan para el agente completo de S3 | ✅ justificado |
| II. Tipos de requisito        | Cada FR de la especificación lleva tipo; las decisiones del plan son «Ingeniería» en research.md                          | ✅               |
| III. Evaluación reproducible  | Historial predicho (SQL final); QM, IM, EX oficiales por grupo de turno; coste por turno con 1–2 llamadas; registro de cada paso; G′ fijada en un registro previo antes del rescate | ✅ |
| IV. Sin eficacia sin ablación | Diseño 2 × 2 con el mismo modelo y muestra: agente (A-min − A0) y estado dentro del agente separados; la estimación es exploratoria, sin veredicto | ✅ |
| V. Integridad de cifras       | Informe 2 × 2, regla de rescate y macros del capítulo IV generados por *script*                                           | ✅               |
| Datos y licencias             | SParC CC BY-SA 4.0; `langgraph` MIT                                                                                       | ✅               |
| Dependencias                  | Estimación con la cota de una corrección por turno antes de cada ejecución real (R7)                                      | ✅               |
| Commits                       | Un commit por tarea en `artefacto/`; instrucción de corrección y registro previo en commits propios antes de ejecutar     | ✅               |

**Nota sobre el principio IV:** el reintento ante error figura en la base A de la constitución como componente fijo no
reivindicado. En 004 el flujo agéntico es el factor que se mide (A-min frente a A0), de modo que no se presenta como
aporte sin su contraste; FR-016 lo trata como hipótesis secundaria.

**Re-check tras la fase 1:** sin cambios. El diseño no modifica ningún archivo congelado: el envoltorio usa A0 y C-min
por composición, el análisis importa `gate/` sin tocarlo y el registro de las configuraciones nuevas solo añade una
importación en `configs/base._load_builtin` (no congelado). Puerta superada.

## Project Structure

### Documentation (this feature)

```text
specs/004-mvp-agente/
├── spec.md
├── plan.md              # este archivo
├── research.md          # fase 0 (R1–R12)
├── data-model.md        # fase 1
├── quickstart.md        # fase 1
├── contracts/
│   ├── agentic.md       # AgenticConfig, bucle, regla del SQL final
│   └── cli.md           # órdenes nuevas o ampliadas
├── preregistro.md       # solo si se activa el rescate
├── checklists/requirements.md
└── tasks.md             # speckit-tasks
```

### Source Code (repository root: `artefacto/`)

```text
artefacto/
├── src/schema_agent/
│   ├── agentic/                    # NUEVO: el flujo agéntico mínimo (FR-002–FR-009, FR-017)
│   │   ├── types.py                # StrEnum: CorrectionTrigger, FinalReason
│   │   ├── steps.py                # Attempt, CorrectionStep, AgenticTurn; trigger_of(); choose_final()
│   │   ├── corrector.py            # CorrectionPrompt (prompt envuelto + bloque), carga de correccion.txt con huella
│   │   ├── graph.py                # StateGraph de LangGraph: nodos generate, execute, correct, choose (R12)
│   │   ├── config.py               # AgenticConfig(Configuration); registro de "A-min" y "A-min-estado"
│   │   └── prompts/correccion.txt  # bloque de corrección (se congela antes de la estimación)
│   ├── factorial/                  # NUEVO: análisis sin modelo (FR-011–FR-016)
│   │   ├── contrast.py             # ContrastBootstrap (cuatro brazos, diferencia de diferencias)
│   │   ├── corrections.py          # estadísticas de corrección y EX tras turno anterior correcto/erróneo
│   │   ├── rescue.py               # RescueRule → RescueDecision; RescueGate → RescueGateReport
│   │   └── report.py               # FactorialEstimator → FactorialEstimate (JSON + Markdown)
│   ├── configs/base.py             # + importación de agentic.config en _load_builtin; PLANNED actualizado
│   ├── harness/estimate.py         # + cota de una corrección por turno (R7)
│   └── cli.py                      # + factorial, rescue-gate; estimate informa la cota con corrección
├── tests/{unit,integration}/
└── resultados/{muestras,factorial}/
analysis/src/tesis/cifras_s3.py     # NUEVO (cierre): macros del capítulo IV desde resultados/factorial/
latex/tesis/cifras_s3.tex           # generado
```

**Structure Decision**: mismo paquete `schema_agent`. El bucle vive en `agentic/`, fuera de `configs/` para no tocar los
módulos congelados, y depende de `configs` (A0, C-min), `state` (analizador) y `harness/sql_exec` (ejecución); nada de
`configs/`, `state/` ni `context/` importa de `agentic/`. El análisis vive en `factorial/`, que importa de `gate/` y no
al revés. `harness/runner.py` no cambia: el envoltorio cumple el contrato `Configuration` de 002.

## Diseño del código

Orientación a objetos con núcleo inmutable (R14 de 003):

- **Objetos de valor inmutables** (`@dataclass(frozen=True, slots=True)`): `Attempt`, `CorrectionStep`, `AgenticTurn`,
  `RescueDecision`, `FactorialEstimate`, `RescueGateReport`.
- **Composición y estrategia:** `AgenticConfig(inner: Configuration, executor: Executor, corrector: CorrectionPrompt,
  extractor: SqlElementExtractor)`; la configuración envuelta es la estrategia de generación. El grafo fija el orden:
  generar con `inner` → ejecutar → `trigger_of()` → (corregir → ejecutar) → `choose_final()`; `answer()` convierte su
  estado final en `ConfigOutput` con 1–2 llamadas y `details["agentic"]`.
- **Interfaces:** `Executor` (`typing.Protocol`, `(db_id, sql) → Execution`) para aislar la base de datos en las
  pruebas; `Configuration` de 002 para el envoltorio y lo envuelto.
- **Grafo de LangGraph** (R12): `AgenticConfig.answer()` invoca un `StateGraph` compilado (nodos `generate`,
  `execute`, `correct`, `choose`; arista condicional tras `execute`). Los nodos usan el `LLMClient` y el ejecutor
  inyectados; sin *checkpointer* ni modelos de LangChain; el estado del grafo solo contiene objetos inmutables.
- **Funciones puras** para lo decidible sin modelo: `trigger_of(execution)`, `choose_final(first, correction)`.
- **Dependencias en un solo sentido:** `data` ← `state` ← `context` ← `configs` ← `agentic`; `factorial` usa `gate`.
- **Tipos y calidad:** `StrEnum` en lugar de cadenas mágicas; `ruff` y `mypy --strict` en `agentic/` y `factorial/`
  (además de los paquetes de 003) sin errores en cada tarea de código; código en inglés y documentación en español.
- **Pruebas:** primero la prueba; una clase de prueba por clase de producción en `agentic/` y `factorial/`; modelo
  simulado programable y ejecutor simulado.

## Complexity Tracking

Sin violaciones de la constitución que justificar.
