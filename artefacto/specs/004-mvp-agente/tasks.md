---
description: "Lista de tareas de la feature 004-mvp-agente"
---

# Tasks: MVP-agente (diseño 2 × 2)

**Input**: documentos de diseño de `specs/004-mvp-agente/` (plan.md, spec.md, research.md R1–R12 (R12: LangGraph), data-model.md,
contracts/ (agentic, cli), quickstart.md).

**Prerequisites**: plan.md y spec.md (obligatorios); arnés de 002, A0, C-min, `state/`, `context/`, `gate/` y muestras
de 003.

**Tests**: incluidos (el plan los exige): `pytest` unitario y de integración con modelo simulado o guionizado y
ejecutor simulado, sin llamadas al proveedor. Cada tarea de prueba se escribe primero y debe fallar antes de su tarea de
implementación.

**Organización**: por historia de usuario, en el orden de prioridad de spec.md (US1 → US4). Rutas relativas a
`artefacto/` salvo las que empiezan por `../`.

**Commits**: uno por tarea en `artefacto/` (constitución 2.1.0), con la tarea marcada `[X]` en este archivo en el
mismo commit. La instrucción de corrección congelada (T030) y el registro previo (T039) van en commits propios **antes**
de las ejecuciones que gobiernan. Los documentos vivos (`PLAN_FASES.md`, `README.md`, `latex/tesis/`) se actualizan en
el commit que cierra el sprint (T046).

**Tareas que requieren a la autora**: T029, T031, T032 y T040 (límite en USD y gasto real), T033 (decisión sobre el
rescate), T039 (aprobación del registro previo). El resto se ejecuta sin clave ni gasto.

**Calidad en cada tarea de código**: `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` (estricto en
`state/`, `context/`, `gate/`, `agentic/` y `factorial/`) sin errores y `uv run pytest` en verde.

**Invariantes de todas las tareas**: no cambian `config/estado.toml`, `src/schema_agent/configs/prompts/`,
`src/schema_agent/configs/a0.py`, `src/schema_agent/configs/stateful.py`, `src/schema_agent/gate/` ni las muestras de
003; el estado solo se deriva del SQL final; ninguna tarea usa SParC dev; ninguna cifra se escribe a mano.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes).
- **[Story]**: historia de usuario a la que pertenece (US1–US4).

---

## Phase 1: Setup

**Purpose**: paquetes nuevos y tipos comunes.

- [X] T001 Añadir `langgraph` (MIT) con `uv add langgraph` (versión fijada en `uv.lock`; si no trae tipos, `ignore_missing_imports` solo para `langgraph` en `[tool.mypy]`) y crear los paquetes `src/schema_agent/agentic/` (con `prompts/`) y `src/schema_agent/factorial/` con su `__init__.py` (docstring en español) y añadir `schema_agent.agentic` y `schema_agent.factorial` a la lista de módulos con `strict = true` de `[tool.mypy]` en `pyproject.toml` (plan, «Diseño del código»; R12)
- [X] T002 [P] Crear `src/schema_agent/agentic/types.py` con los `StrEnum` de data-model.md: `CorrectionTrigger` = `error` | `timeout` | `empty`; `FinalReason` = `first_ok` | `corrected` | `no_change` | `kept_first_corrected_failed` | `kept_first_corrected_unparsable` | `kept_first_corrected_empty` | `kept_first_correction_overflow` (el último, para una corrección que supera la ventana de contexto); prueba de valores en `tests/unit/test_agentic_types.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: contabilidad del gasto en turnos con dos llamadas y doble de pruebas guionizado. Hoy el arnés suma el
coste de un turno a `run.spent_usd` solo cuando el turno se registra; si una ejecución se detiene en la llamada de
corrección (límite de gasto o reintentos agotados), el coste de la primera llamada ya gastado no quedaría en `run.json`
(principio III).

**⚠️ CRITICAL**: ninguna historia empieza antes de que T004 pase.

- [X] T003 Prueba de integración en `tests/integration/test_runner_partial_turn.py`: una configuración de prueba que hace dos llamadas por turno con el cliente simulado; con un límite que permite la primera y no la segunda, `run_dialogues` termina en `stopped_budget` y `run.json` registra en `spent_usd` el coste de la primera llamada; lo mismo con `RetriesExhausted` en la segunda (`stopped_error`); la reanudación vuelve a hacer el turno completo y el total gastado sigue siendo la suma real de llamadas
- [X] T004 En `src/schema_agent/harness/runner.py`, al capturar `BudgetExceeded` o `RetriesExhausted`, sincronizar `run.spent_usd` con `client.spent_usd` (si hay cliente) antes de `store.write_run(run)`, y registrar en `run.json` el coste de los turnos incompletos (`partial_turn_usd`, acumulado; campo nuevo con valor por defecto en `src/schema_agent/models.py` para que los `run.json` de S1 y S2 se sigan cargando) hasta que pase T003
- [X] T005 [P] Crear `tests/fixtures/scripted.py` con `ScriptedClient(LLMClient)`: devuelve una cola fija de respuestas (una por llamada, en orden), cuenta *tokens* como `FakeClient`, registra los *prompts* recibidos y lanza si la cola se agota; prueba mínima en `tests/unit/test_scripted_client.py`

**Checkpoint**: el gasto real de cualquier turno, completo o no, queda en `run.json`.

---

## Phase 3: User Story 1 - Construir A-min y A-min + estado y comprobarlos sin modelo (Priority: P1) 🎯 MVP

**Goal**: las dos configuraciones agénticas de extremo a extremo en el arnés, con modelo guionizado y ejecutor simulado.

**Independent Test**: A-min y A-min-estado sobre una muestra pequeña con el modelo simulado: corrección solo ante
error, tiempo agotado o vacío, como máximo una por turno; SQL final según FR-004; procedencia del estado al 100 %;
dos ejecuciones idénticas.

### Tests for User Story 1 ⚠️

- [X] T006 [P] [US1] Prueba unitaria en `tests/unit/test_agentic_steps.py` (contracts/agentic.md, «Funciones puras»): `trigger_of` → `error` con SQL vacío y con `ok = False`, `timeout` con `timed_out`, `empty` con `ok = True` y cero filas, `None` con filas; `choose_final` en cada rama de FR-004 (`no_change` si el SQL corregido es idéntico; `kept_first_corrected_unparsable` si está vacío o no se analiza; `kept_first_corrected_failed` si falla al ejecutarse; `kept_first_corrected_empty` si el disparo fue `empty` y la corrección también devuelve cero filas; `corrected` en otro caso); validaciones de `AgenticTurn`: «`correction is None` ⇔ `reason == first_ok`» y «`final_sql` es `first.sql` o `correction.attempt.sql`»; `to_dict()` estable; casos límite de spec.md (vacío legítimo, la corrección empeora, respuesta de corrección vacía)
- [X] T007 [P] [US1] Prueba unitaria en `tests/unit/test_correction_prompt.py`: `CorrectionPrompt.build(generation_prompt, sql, trigger, message)` = el *prompt* de generación seguido del bloque con `{first_sql}`, `{trigger}` y `{message}` sustituidos (R2, FR-005); `sha256` del archivo; error si faltan marcadores en la plantilla
- [X] T008 [P] [US1] Prueba unitaria en `tests/unit/test_agentic_config.py` con `ScriptedClient` y un ejecutor simulado: escenarios 1 y 2 de US1 (una llamada sin disparo; una corrección con el SQL y el mensaje de error, SQL final por FR-004); la llamada de corrección de `A-min-estado` contiene el bloque de estado y el subesquema restringido de la generación; `llm_calls` con 1 o 2 llamadas y `details["agentic"]` según data-model.md junto a los detalles de la configuración envuelta; identidad (R5): `name`, `version = "1"`, `uses_predicted_sql`, `params_sha256` de la envuelta, `prompt_sha256` que cambia si cambia el *prompt* envuelto o `correccion.txt`; `build_prompt` delega en la envuelta; reserva de gasto: si `spent + cota(generación) + cota(corrección) > límite` (cotas de contracts/agentic.md), `BudgetExceeded` antes de cualquier llamada; `ContextOverflow` en la corrección → se conserva el primer SQL con `kept_first_correction_overflow`; nunca más de una corrección
- [X] T009 [P] [US1] Prueba unitaria en `tests/unit/test_agentic_graph.py` (R12): la topología del grafo compilado es exactamente `generate → execute`, arista condicional `execute → {correct, choose}`, `correct → execute` como máximo una vez y `choose → END` (comprobado con `get_graph()`); con nodos simulados, cada camino (sin disparo; disparo y corrección aceptada; disparo y corrección rechazada) recorre los nodos esperados; el grafo no usa *checkpointer*; el estado del grafo no se modifica en el sitio
- [X] T010 [P] [US1] Prueba de integración en `tests/integration/test_run_agentic.py`: `run_dialogues` con `A-min` y `A-min-estado` sobre diálogos de prueba, `ScriptedClient` y bases reales de SParC *train*: escenario 3 (el historial del turno siguiente es el SQL final; el estado registrado de cada turno coincide con el reconstruido con `StateTracker.replay` sobre los SQL finales, FR-007, FR-008); escenario 4 (dos ejecuciones con las mismas respuestas dan `turns.jsonl` idénticos salvo latencias y fechas); reanudación tras parar a mitad de un diálogo con un turno corregido: registros idénticos a los de una ejecución sin parada (FR-018)

### Implementation for User Story 1

- [X] T011 [US1] Redactar `src/schema_agent/agentic/prompts/correccion.txt` (en inglés, como `a0.txt`; borrador hasta T030) con un bloque que presenta el SQL del primer intento (`{first_sql}`), el motivo (`{trigger}`) y el mensaje (`{message}`) y pide un único SQL corregido en el mismo formato de salida que la generación; implementar `CorrectionPrompt` en `src/schema_agent/agentic/corrector.py` hasta que pase T007
- [X] T012 [US1] Implementar `Attempt`, `CorrectionStep`, `AgenticTurn` (`frozen=True, slots=True`, `to_dict()`), `trigger_of` y `choose_final` en `src/schema_agent/agentic/steps.py` (data-model.md, contracts/agentic.md) hasta que pase T006; «no analizable» con `SqlElementExtractor` de 003 (R4)
- [X] T013 [US1] Implementar en `src/schema_agent/agentic/graph.py` la construcción del `StateGraph` (estado `TypedDict` con `Attempt` y `CorrectionStep` inmutables; nodos `generate`, `execute`, `correct`, `choose` que reciben por cierre solo el cliente, el ejecutor, el corrector y el extractor; arista condicional con `trigger_of`; `recursion_limit` fijo; compilado sin *checkpointer*) hasta que pase T009
- [X] T014 [US1] Implementar en `src/schema_agent/agentic/config.py` el `Executor` (`typing.Protocol`, `(db_id, sql) → Execution`) con su implementación por defecto sobre `harness/sql_exec.execute(db_path(db_id), sql, timeout_s=30.0)`, y `AgenticConfig(Configuration)` con inyección por constructor (`inner`, `executor`, `corrector`, `extractor_for: db_id → SqlElementExtractor`, `client`; el extractor se construye en `start_dialogue`; «analizable» = `extract(sql).parse_status == ParseStatus.OK`) que compila el grafo de T013 una vez y en `answer()` hace `_reserve` (reserva de gasto para dos llamadas antes de la primera, con las cotas de contracts/agentic.md), invoca el grafo y convierte su estado final en `ConfigOutput` (R12); registrar la versión de `langgraph` en `run.json` mediante un campo nuevo `Run.deps: dict` (vacío por defecto, para que los `run.json` de S1 y S2 se sigan cargando) en `src/schema_agent/models.py`, rellenado por el arnés si la configuración expone `deps`; fábricas registradas `AMin` (`@register("A-min")`, envuelve `ConfigA0`) y `AMinState` (`@register("A-min-estado")`, envuelve `CMin` con `config/estado.toml`), `sprint = "S3"`, `label` «A-min» y «A-min + estado»; importar el módulo en `_load_builtin` de `src/schema_agent/configs/base.py` y retirar de `PLANNED` lo que quede construido; hasta que pase T008
- [X] T015 [US1] Hacer pasar T010 (sin cambios en `harness/runner.py` salvo T004) y comprobar que la interfaz (`src/schema_agent/ui/`) muestra las pestañas y los turnos de una ejecución de `A-min-estado` con el modelo `simulado` (ampliar la prueba e2e existente si la vista de detalles necesita el paso de corrección)
- [X] T016 [P] [US1] Prueba unitaria en `tests/unit/test_estimate_agentic.py`: `estimate` con `A-min` informa coste sin correcciones, con una corrección por turno (cota, con el *prompt* de `correction_prompt_bound`) y cota superior de salida; las configuraciones de una llamada no cambian su salida (R7, FR-010)
- [X] T017 [US1] Implementar `correction_prompt_bound(ti)` en `AgenticConfig` y la cota con corrección en `src/schema_agent/harness/estimate.py` y en la salida de `arnes estimate` (`src/schema_agent/cli.py`) hasta que pase T016
- [X] T018 [US1] Prueba de humo sin gasto: `arnes run --config A-min` y `--config A-min-estado --model simulado` sobre 3 diálogos de la muestra de ajuste de S2; comprobar en `turns.jsonl` el paso agéntico y en `run.json` las huellas; no se versiona la ejecución (SC-001)

**Checkpoint**: US1 completa sin gasto; las dos configuraciones agénticas funcionan en el arnés y la interfaz.

---

## Phase 4: User Story 2 - Estimar el diseño 2 × 2 en el grupo de ajuste y decidir el rescate (Priority: P2)

**Goal**: informe 2 × 2 desde los registros y regla de rescate por *script*.

**Independent Test**: con cuatro ejecuciones simuladas sobre la misma muestra, `arnes factorial` genera el mismo
informe dos veces y aplica la regla de FR-013.

### Tests for User Story 2 ⚠️

- [X] T019 [P] [US2] Prueba unitaria en `tests/unit/test_contrast_bootstrap.py`: `ContrastBootstrap` (R8) con cuatro brazos pareados por diálogo: la estimación puntual de la diferencia de diferencias coincide con el cálculo directo en un caso pequeño; con `resamples` y `seed` fijos el intervalo es reproducible; error si los brazos no comparten diálogos; los contrastes de dos brazos coinciden con `PairedBootstrap` de `gate/stats.py`
- [X] T020 [P] [US2] Prueba unitaria en `tests/unit/test_corrections_stats.py` con registros sintéticos: tasa de corrección, proporción que cambia el SQL, incorrecto→correcto, correcto→incorrecto (EX del primer SQL frente al final, recalculada con la evaluación oficial), recuento por `CorrectionTrigger` y `FinalReason`; EX en t ≥ 2 tras turno anterior correcto y tras turno anterior erróneo por configuración (FR-012)
- [X] T021 [P] [US2] Prueba unitaria en `tests/unit/test_rescue_rule.py` en los bordes de FR-013: +3,99 pp con límite > 0 → no; +4,00 pp con límite > 0 → sí; +6 pp con límite = 0 → no; umbrales como constantes con nombre
- [X] T022 [P] [US2] Prueba de integración en `tests/integration/test_factorial_cli.py`: cuatro ejecuciones con el modelo simulado sobre la misma muestra → `arnes factorial --runs …` escribe `resultados/factorial/<id>/informe.json` e `informe.md` con los campos de `FactorialEstimate` (data-model.md); repetir da el mismo JSON (SC-003); errores y salida ≠ 0 con muestras o modelos distintos, o con configuraciones en otro orden (contracts/cli.md)

### Implementation for User Story 2

- [X] T023 [P] [US2] Implementar `ContrastBootstrap` en `src/schema_agent/factorial/contrast.py` (importa `Interval` y `PairedBootstrap` de `gate/stats.py` sin modificarlo) hasta que pase T019
- [X] T024 [P] [US2] Implementar las estadísticas de corrección y el desglose por turno anterior en `src/schema_agent/factorial/corrections.py` (reutiliza `by_dialogue`, `dialogue_ratio` y `pct` de `gate/measures.py`) hasta que pase T020
- [X] T025 [P] [US2] Implementar `RescueRule` → `RescueDecision` (`activate`, efecto, límite inferior, umbrales) en `src/schema_agent/factorial/rescue.py` hasta que pase T021
- [X] T026 [US2] Implementar `FactorialEstimator` → `FactorialEstimate` en `src/schema_agent/factorial/report.py` (métricas por configuración, efectos `agent`, `state_in_agent`, `state_single_call` e `interaction`, correcciones, desglose, coste por turno con `cost_per_turn`, G1(b) de `A-min-estado` con `table_recall_from_records`, procedencia de `A-min-estado` con `StateTracker.replay` sobre los SQL finales, regla de rescate) y la orden `arnes factorial` en `src/schema_agent/cli.py` hasta que pase T022
- [X] T027 [US2] Construir la muestra de estimación con `uv run arnes sample --group tuning --n 225 --seed 2026` y versionar `resultados/muestras/s2_tuning_s2026_n225.json`; comprobar en la salida que coincide con el grupo de ajuste completo (FR-011, R6)
- [X] T028 [US2] Revisión de código de `agentic/`, `factorial/` y los cambios de `harness/` (`/code-review`) y aplicación de los hallazgos confirmados, antes de cualquier gasto
- [X] T029 [US2] (autora: límite en USD) Pruebas de humo con el modelo real: `uv run arnes sample --group confirmation --n 5 --seed 2026`, `arnes estimate` de las dos configuraciones sobre esa muestra (FR-010) y ejecuciones de `A-min` y `A-min-estado` con `gemini-2.5-flash-lite` sobre esos 5 diálogos (fuera del grupo de ajuste); revisar solo formato de respuestas, disparos y registros, sin leer métricas (FR-005); las ejecuciones no se versionan
- [X] T030 [US2] Congelar `src/schema_agent/agentic/prompts/correccion.txt` (con los arreglos de formato de T029, si los hay) en un commit propio y anotar su huella en `specs/004-mvp-agente/research.md` antes de T032 (FR-005)
- [X] T031 [US2] (autora: revisa) Estimaciones de coste de `A0`, `C-min`, `A-min` y `A-min-estado` sobre `resultados/muestras/s2_tuning_s2026_n225.json` con `arnes estimate`; presentar las tres cifras a la autora para que fije los límites (FR-010, SC-005)
- [X] T032 [US2] (autora: límite en USD por ejecución) Ejecutar las cuatro configuraciones con `arnes run --model gemini-2.5-flash-lite --budget-usd <límite>` sobre la muestra de estimación; versionar los resúmenes según las reglas de `resultados/` y anotar en `research.md` el gasto real de cada ejecución
- [X] T033 [US2] `uv run arnes factorial --runs <A0> <C-min> <A-min> <A-min-estado>`; versionar el informe; anotar en `specs/004-mvp-agente/research.md` los tres efectos, la interacción y el resultado de la regla; (autora) decisión sobre el rescate anotada antes de cualquier ejecución en el grupo de rescate (SC-006)

**Checkpoint**: estimación 2 × 2 y decisión de rescate registradas. Si no se activa el rescate, se salta la fase 5.

---

## Phase 5: User Story 3 - Registro previo y confirmación sobre el grupo de rescate (Priority: P3, condicional)

**Goal**: solo si T033 activa el rescate: registro previo, una confirmación y compuerta G′.

**Omitida** (T033, decisión de la autora 2026-12-02): el rescate no se activa; T034–T041 no se ejecutan.

**Independent Test**: el registro previo está en un commit anterior a la primera ejecución en el grupo de rescate; el
informe de `arnes rescue-gate` nombra los criterios que fallan.

- [ ] T034 [P] [US3] Prueba unitaria en `tests/unit/test_rescue_gate.py` con registros sintéticos en los bordes de FR-015: G1(b) 94,99 / 95,00 %; G2′ +2,99 / +3,00 pp y límite inferior ≤ 0 / > 0; G3′ IM −1,01 / −1,00 pp y grupo −3,01 / −3,00 pp; G4′ 1,101 / 1,100 × A-min; procedencia < 100 %; hipótesis secundaria del agente y la interacción sin veredicto
- [ ] T035 [US3] Implementar `RescueGate` → `RescueGateReport` en `src/schema_agent/factorial/rescue.py` y la orden `arnes rescue-gate` en `src/schema_agent/cli.py` (exige el mismo registro previo en las cuatro ejecuciones y una muestra del grupo de rescate) hasta que pase T034; prueba de integración en `tests/integration/test_rescue_gate_cli.py`
- [ ] T036 [US3] Construir la muestra con `uv run arnes sample --group rescue --n 364 --seed 2026` (si la capacidad no alcanza, el *script* falla y n se reduce a la capacidad, con la diferencia mínima detectable de `arnes power`); versionar
- [ ] T037 [US3] Estimaciones de coste de las cuatro configuraciones sobre la muestra de rescate (FR-010)
- [ ] T038 [US3] Redactar `specs/004-mvp-agente/preregistro.md` (FR-014): muestra y su huella, las cuatro configuraciones con sus huellas (incluida `correccion.txt`), criterios G′ y umbrales, hipótesis secundaria, *script* de análisis y su commit, límites de gasto
- [ ] T039 [US3] (autora: aprueba) Commit propio del registro previo antes de cualquier ejecución (SC-007)
- [ ] T040 [US3] (autora: límite en USD por ejecución) Una ejecución de cada configuración con `arnes run --prereg specs/004-mvp-agente/preregistro.md` sobre la muestra de rescate (FR-016); anotar el gasto real en `research.md`
- [ ] T041 [US3] `uv run arnes rescue-gate --runs … --prereg specs/004-mvp-agente/preregistro.md`; versionar el informe y anotar el veredicto en `research.md`

**Checkpoint**: veredicto del rescate registrado (o fase omitida por T033).

---

## Phase 6: User Story 4 - Cierre del sprint y documentos vivos (Priority: P4)

**Goal**: capítulo IV, README y `PLAN_FASES.md` con cifras generadas por *script*.

**Independent Test**: la tesis compila con las macros nuevas y sin cifras escritas a mano.

- [X] T042 [P] [US4] Figura del flujo de A-min derivada de la topología del grafo compilado (`get_graph()`, nodos y aristas de T013; con el estado en A-min + estado) y dibujada en Python con el estilo común en `../analysis/src/tesis/diagrama_amin.py`, exportada en PDF a la carpeta de figuras que usa la tesis
- [X] T043 [US4] `../analysis/src/tesis/cifras_s3.py` y objetivo `cifras-s3` en `../Makefile`: macros de la estimación 2 × 2 (y, si existe, de la compuerta G′) desde `resultados/factorial/` y `resultados/compuerta/` a `../latex/tesis/cifras_s3.tex`
- [X] T044 [US4] Sección «MVP-agente» del capítulo IV en `../latex/tesis/capitulos/05-implementacion.tex` (diseño 2 × 2, flujo, muestra, resultados con las macros de T043, decisión de rescate, limitaciones: muestra que contiene el ajuste de S2, también en el efecto de referencia C-min − A0; potencia de la interacción); compila con `make tesis`

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T045 Validar `specs/004-mvp-agente/quickstart.md` de principio a fin con lo ya ejecutado (sin gasto nuevo) y corregir órdenes o rutas que hayan cambiado
- [X] T046 Cierre: `README.md` de `artefacto/` (cómo reproducir la estimación 2 × 2), `../README.md` y `../PLAN_FASES.md` (una línea por paso, con cuota y gasto), tareas marcadas; comprobaciones de calidad completas; commit de cierre del sprint (FR-019)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** → **US1 (3)** → **US2 (4)** → **US3 (5, condicional)** → **US4 (6)** → **Polish (7)**.
- US2 necesita US1 completa (las configuraciones) y T028 (revisión) antes de gastar.
- US3 solo se ejecuta si T033 activa el rescate; T034–T035 pueden prepararse antes, sin gasto.
- US4 necesita T033 (y T041 si hubo rescate).

### Within Each User Story

- Pruebas antes que la implementación (deben fallar primero).
- T011 y T012 antes que T013; T013 antes que T014; T014 antes que T015 y T017.
- T023–T025 antes que T026; T026 antes que T033.
- T030 (congelación) antes que T032; T039 (registro previo) antes que T040.

### Parallel Opportunities

- T002 con T001 hecho; T005 con T003–T004.
- T006, T007, T008, T009, T010 y T016 (archivos de prueba distintos).
- T019–T022 y después T023–T025.
- T034 durante la fase 4; T042 en cuanto exista el informe.

---

## Parallel Example: User Story 1

```text
T006 tests/unit/test_agentic_steps.py
T007 tests/unit/test_correction_prompt.py
T008 tests/unit/test_agentic_config.py
T009 tests/unit/test_agentic_graph.py
T010 tests/integration/test_run_agentic.py
T016 tests/unit/test_estimate_agentic.py
```

## Parallel Example: User Story 2

```text
T019 tests/unit/test_contrast_bootstrap.py
T020 tests/unit/test_corrections_stats.py
T021 tests/unit/test_rescue_rule.py
T022 tests/integration/test_factorial_cli.py
```

## Implementation Strategy

### MVP first (US1)

1. Fases 1 y 2: la contabilidad del gasto en turnos parciales (T004) es la primera puerta.
2. Fase 3 (US1): A-min y A-min + estado con modelo simulado.
3. **Parar y validar**: prueba de humo T018, sin gasto.

### Incremental delivery

1. US2: análisis sin modelo y revisión de código; después humo real, congelación y las cuatro ejecuciones (límites de la
   autora).
2. US3 solo si la regla lo activa.
3. US4 y cierre.

### Notes

- Ninguna tarea llama al proveedor real salvo T029, T032 y, si procede, T040.
- Ninguna cifra se escribe a mano: todo sale de `resultados/` o de la salida de las órdenes.
