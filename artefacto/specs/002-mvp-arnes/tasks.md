---
description: "Lista de tareas de la feature 002-mvp-arnes"
---

# Tasks: MVP — arnés de evaluación multiturno con la configuración P

**Input**: documentos de diseño de `specs/002-mvp-arnes/` (plan.md, spec.md, research.md, data-model.md, contracts/,
quickstart.md, ui/).

**Prerequisites**: plan.md y spec.md (obligatorios); research.md (R1–R10), data-model.md, contracts/ (cli, configuracion,
ui), ui/ (maquetas y sistema de diseño aprobados en la fase 15b).

**Tests**: incluidos, porque el plan los exige (sección *Testing*): `pytest` unitario y de integración con un modelo
simulado, sin llamadas al proveedor, y `pytest-playwright` de extremo a extremo para la interfaz.

**Organización**: por historia de usuario, en el orden de prioridad de spec.md (US1 → US4). Rutas relativas a
`artefacto/`.

**Commits**: uno por tarea en `artefacto/` (constitución 2.1.0); los documentos vivos (`PLAN_FASES.md`, `README.md`,
`latex/tesis/`) se actualizan en el commit que cierra el sprint (T069).

**Tareas que requieren a la autora**: T036 (fijar el modelo con su clave) y T067–T068 (gasto real con el proveedor);
el resto se ejecuta sin clave ni gasto.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes).
- **[Story]**: historia de usuario a la que pertenece (US1–US4).

---

## Phase 1: Setup (infraestructura compartida)

**Purpose**: proyecto `uv`, dependencias, datos de terceros fijados y carpetas.

- [X] T001 Crear el proyecto uv con Python 3.12 en `pyproject.toml`: paquete `schema_agent` en `src/`, orden `arnes = "schema_agent.cli:main"`, dependencias `google-genai`, `nltk`, `sqlparse`, `tqdm`, `python-dotenv`, `fastapi`, `uvicorn`, `jinja2`, `python-multipart`; grupo dev `pytest`, `pytest-playwright`; y los paquetes vacíos `src/schema_agent/{data,harness,configs,llm,metrics,runlog,ui}/__init__.py`
- [X] T002 [P] Añadir a `../.gitignore` las rutas `artefacto/runs/` y `artefacto/.venv/`, y crear `resultados/.gitkeep` (versionado) y `runs/.gitkeep` excluido (FR-015)
- [X] T003 [P] Copiar el código oficial de evaluación de `taoyds/test-suite-sql-eval`, commit `e97acc546ecbee8fa27fa8dbf025ef61493a876c`, en `vendor/test_suite_sql_eval/` (`evaluation.py`, `process_sql.py`, `exec_eval.py`, `exec_subprocess.py`, `parse.py`, `LICENSE`) sin modificar su lógica, con `PROCEDENCIA.md` (URL, commit, fecha de copia, archivos, licencia Apache-2.0) (R1)
- [X] T004 [P] Copiar HTMX (versión exacta fijada, archivo `htmx.min.js`) en `src/schema_agent/ui/static/htmx.min.js` con el texto exacto de la licencia de esa versión en `src/schema_agent/ui/static/LICENSE-htmx.txt` (R10)
- [X] T005 [P] Crear `config/precios.toml` con la estructura `[modelos."<nombre>"] input_usd_per_mtok, output_usd_per_mtok, fuente, fecha` y una entrada `simulado` con precios de prueba (0,10 y 0,40 USD por millón); el modelo real se añade en T036 (R4)
- [X] T006 [P] Configurar pytest en `pyproject.toml` (`testpaths = ["tests"]`, marcador `e2e`) y crear `tests/conftest.py` con la fixture `sparc_root` que apunta a `../datos_externos/sparc/extraido/sparc/` y omite las pruebas de datos si no existe; instalar el navegador de las pruebas con `uv run playwright install chromium`

---

## Phase 2: Foundational (prerrequisitos bloqueantes)

**Purpose**: datos, entidades, interfaz común de configuración, cliente del modelo, ejecución SQL, registro y adaptador
de métricas. Ninguna historia empieza antes de terminar esta fase.

**⚠️ CRITICAL**: T016–T017 validan la métrica oficial (SC-004, riesgo de R1) antes de construir nada encima.

- [X] T007 [P] Implementar las entidades de data-model.md como dataclasses en `src/schema_agent/models.py`: `Dialogue` (`split` «"train" | "dev"», `index`, `db_id`, `questions`, `gold_sql`), `TurnInput` (`turn` 1..n, `previous_questions`, `previous_predicted_sql` «nunca las de referencia», `question`, `schema_ddl`, `db_id`), `LLMCall`, `ConfigOutput` (`sql` «puede ser vacía», `raw_response`, `llm_calls`), `TurnRecord` (`status` «ok | empty_sql | context_overflow», `qm`/`ex` «0 | 1», `turn_group` «1..4 | >4», `execution` con `rows` «≤ 100»), `Run` (`state` «planned | running | completed | stopped_budget | stopped_error | interrupted | cancelled») y `MetricsSummary`, con serialización a JSON
- [X] T008 [P] Implementar la carga de SParC en `src/schema_agent/data/sparc.py`: leer `train.json`/`dev.json` y `tables.json` desde la copia local sin modificarla (FR-003), devolver `Dialogue` y calcular la huella SHA-256 del archivo
- [X] T009 [P] Implementar el esquema en `src/schema_agent/data/schema.py`: sentencias `CREATE TABLE` desde `sqlite_master` de `database/<db_id>/<db_id>.sqlite`, espacios normalizados, caché por base, y claves foráneas de `tables.json` añadidas como comentario SQL si el DDL no las declara; devolver también cuántas bases necesitaron el complemento (FR-003b, R8)
- [X] T010 [P] Implementar la muestra en `src/schema_agent/data/sample.py`: agrupar *train* por base, ordenar bases por nombre, barajar con `random.Random(seed)`, tomar n bases y un diálogo de cada una con el mismo generador; escribir y leer `resultados/muestras/<split>_s<seed>_n<n>.json` con `source_sha256`, y fallar si la huella no coincide (FR-004, R7)
- [X] T011 [P] Implementar el ejecutor SQL en `src/schema_agent/harness/sql_exec.py`: `sqlite3` en modo solo lectura (`file:...?mode=ro`), manejador de progreso que corta a los 30 s, devuelve `{ok, rows (≤ 100), error, elapsed_s, timed_out}` (FR-006, R6)
- [X] T012 [P] Definir la interfaz `Configuration` (`name`, `version`, `start_dialogue(db_id)`, `answer(turn_input) -> ConfigOutput`) y el registro por nombre en `src/schema_agent/configs/base.py` (contracts/configuracion.md, FR-002)
- [X] T013 Implementar el cliente común del modelo en `src/schema_agent/llm/client.py`: interfaz `LLMClient` con `count_tokens`, `generate` (temperatura 0 y demás parámetros fijados, FR-012), cálculo de coste con `config/precios.toml`, reintentos ante fallos transitorios (5 reintentos, esperas 2, 4, 8, 16, 32 s, cada uno registrado en `LLMCall.retries`, R5) y la clave leída de `GEMINI_API_KEY` en `../.env`, nunca escrita en registros (FR-014, FR-020)
- [X] T014 [P] Implementar el cliente simulado en `src/schema_agent/llm/fake.py` (modelo `simulado`): respuestas deterministas configurables (por defecto devuelve el SQL de referencia del turno o un SQL fijo), *tokens* proporcionales a la longitud, latencia configurable y fallos transitorios inyectables, para las pruebas y para la interfaz (SC-009)
- [X] T015 [P] Implementar el cliente Gemini en `src/schema_agent/llm/gemini.py` sobre `google-genai`: `generate` con temperatura 0, `count_tokens` con la API de conteo, *tokens* de salida incluido el razonamiento interno, nombre y versión del modelo tal como los devuelve el proveedor (R3)
- [X] T016 Implementar el adaptador de métricas en `src/schema_agent/metrics/official.py`: por turno, QM con `get_sql` + `rebuild_sql_val` + `rebuild_sql_col` + `Evaluator.eval_exact_match` y EX con `eval_exec_match` del código de `vendor/` (sin `plug_value`, sin `keep_distinct`); contar `qm_parse_failed`; agregar QM, IM (= `joint_all`) y EX y los grupos de turno 1, 2, 3, 4, > 4 con su número de turnos (FR-007, FR-008, R1)
- [X] T017 Prueba de integración en `tests/integration/test_official_metrics.py`: (a) con las consultas de referencia de la muestra como predicciones, QM, IM y EX = 100 % (SC-004); (b) los agregados del adaptador coinciden con la salida de `evaluate()` oficial sobre los mismos archivos de predicción y referencia; si alguna referencia no se analiza o no se ejecuta, la prueba lo lista y se informa a la autora antes de seguir (R1)
- [X] T018 [P] Implementar el registro en `src/schema_agent/runlog/store.py`: `runs/<run_id>/run.json` (metadatos y estado) y `runs/<run_id>/turns.jsonl` (una línea por turno, escrita y sincronizada con `fsync` al terminar cada turno), lectura de los turnos registrados y escritura de `resultados/<run_id>/resumen.json` sin rutas locales (FR-011, FR-015, R5)
- [X] T019 [P] Pruebas unitarias en `tests/unit/test_data.py`: la muestra con semilla 2026 da 20 diálogos de 20 bases distintas y es idéntica al repetirla; el DDL de una base contiene sus claves primarias y foráneas y ninguna fila; el ejecutor corta una consulta lenta y rechaza escrituras (FR-003b, FR-004, FR-006)
- [X] T020 Crear el esqueleto de la orden en `src/schema_agent/cli.py` con `argparse` y los subcomandos de contracts/cli.md (`sample`, `estimate`, `run`, `metrics`, `check-gold`, `models`, `ui`), e implementar ya `sample` (escribe o comprueba la muestra) y `models` (lista los modelos disponibles para la clave; sin clave, mensaje y salida ≠ 0)

**Checkpoint**: datos, métrica oficial validada (SC-004), cliente del modelo y registro listos.

---

## Phase 3: User Story 1 - Evaluar la configuración P sobre una muestra de SParC (Priority: P1) 🎯 MVP

**Goal**: `arnes run --config P` recorre los 20 diálogos con historial predicho, ejecuta el SQL y produce QM, IM y EX
agregadas y por grupo de turno.

**Independent Test**: con el modelo `simulado`, lanzar la evaluación de P sobre la muestra y comprobar métricas
agregadas y por grupo de los 20 diálogos, y que cada turno t > 1 registra en `input.previous_predicted_sql` las
consultas producidas y nunca las de referencia.

### Tests for User Story 1

- [X] T021 [P] [US1] Prueba unitaria en `tests/unit/test_turn_input.py`: la entrada del turno t + 1 contiene las consultas producidas en 1..t (vacía si un turno no produjo SQL) y nunca las de referencia (FR-005, SC-001)
- [X] T022 [P] [US1] Prueba unitaria en `tests/unit/test_config_p.py`: el *prompt* de P contiene solo las preguntas anteriores numeradas, la pregunta actual y el esquema; ignora `previous_predicted_sql`; hace exactamente una llamada; extrae el primer bloque SQL o el texto completo; respuesta vacía → `empty_sql` (FR-001, R9)
- [X] T023 [P] [US1] Prueba de integración en `tests/integration/test_run_p.py`: ejecución de P con el modelo `simulado` sobre la muestra; resumen con QM, IM, EX y grupos 1, 2, 3, 4, > 4 con n; un SQL no ejecutable cuenta como incorrecto en EX, queda registrado y el diálogo continúa con esa consulta como historial (US1-1 a US1-4)

### Implementation for User Story 1

- [X] T024 [P] [US1] Escribir la plantilla de P en inglés en `src/schema_agent/configs/prompts/p.txt` (instrucción breve, esquema, preguntas anteriores numeradas, pregunta actual, «responde solo con SQL») (R9)
- [X] T025 [US1] Implementar la configuración P en `src/schema_agent/configs/p.py`: `start_dialogue` sin estado; `answer` construye el *prompt* desde la plantilla, hace una sola llamada por el cliente común y extrae el SQL; `version` y huella SHA-256 de la plantilla; registrada como `P` (FR-001, FR-002)
- [X] T026 [US1] Implementar la construcción de la entrada del turno en `src/schema_agent/harness/turn_input.py` a partir de las preguntas y las consultas producidas del diálogo (FR-005)
- [X] T027 [US1] Implementar el conductor de diálogos en `src/schema_agent/harness/runner.py`: por diálogo, `start_dialogue`, por turno construir la entrada, llamar a la configuración, detectar `context_overflow` con el conteo previo (registrar como fallo, sin truncar), ejecutar el SQL, calcular QM y EX del turno con el adaptador, asignar `turn_group` y escribir el `TurnRecord`; al terminar, escribir el resumen (FR-005, FR-006, FR-008)
- [X] T028 [US1] Implementar `arnes run` en `src/schema_agent/cli.py`: crear `run.json` (`run_id` = `<fecha>_<config>_<split>_s<seed>`, configuración, versión, huella del *prompt*, modelo, decodificación, muestra, `eval_code` {repo, commit `e97acc5`}), conducir la ejecución y mostrar el resumen; `--budget-usd` obligatorio (el control de gasto se completa en US2); hasta T034, `run` rechaza cualquier modelo distinto de `simulado` con un mensaje, para que ninguna ejecución real pueda superar el límite (SC-006) (FR-011, FR-013)

**Checkpoint**: US1 funciona de extremo a extremo con el modelo simulado.

---

## Phase 4: User Story 2 - Coste estimado y registro completo de cada ejecución (Priority: P2)

**Goal**: estimación previa con cota superior, confirmación, límite en USD que detiene la ejecución, reanudación sin
repetir llamadas y registro completo por turno.

**Independent Test**: `arnes estimate` da coste estimado y cota; una ejecución con límite menor que la estimación se
detiene con `stopped_budget` y se reanuda sin repetir llamadas; el registro contiene todos los campos de FR-011.

### Tests for User Story 2

- [X] T029 [P] [US2] Prueba unitaria en `tests/unit/test_cost.py`: coste por llamada con `config/precios.toml`; estimación = *tokens* de entrada contados + salida estimada (longitud de las referencias × 1,5); cota = máximo de salida × turnos (R4)
- [X] T030 [P] [US2] Prueba unitaria en `tests/unit/test_budget_resume.py`: con el modelo `simulado`, un límite bajo detiene la ejecución antes de superar el límite (`spent_usd` ≤ `budget_usd`, SC-006), el estado pasa a `stopped_budget`, y al reanudar con un límite mayor continúa en el primer turno sin registro sin repetir llamadas (FR-013)
- [X] T031 [P] [US2] Prueba unitaria en `tests/unit/test_retries.py`: los fallos transitorios inyectados se reintentan y quedan en `LLMCall.retries`; si se agotan los 5 reintentos, la ejecución pasa a `stopped_error` y es reanudable (R5)

### Implementation for User Story 2

- [X] T032 [US2] Implementar la estimación en `src/schema_agent/harness/estimate.py`: *tokens* de entrada contados con el cliente (sin coste), salida estimada y cota superior, en USD (FR-010, R4)
- [X] T033 [US2] Implementar `arnes estimate` y la confirmación interactiva de `arnes run` (salvo `--yes`; cancelar deja el estado `cancelled`) en `src/schema_agent/cli.py` (FR-010, US2-1)
- [X] T034 [US2] Añadir el control de gasto en `src/schema_agent/llm/client.py`: antes de cada llamada, si gasto acumulado + cota de la llamada > límite, lanzar `BudgetExceeded`; el conductor lo captura, marca `stopped_budget` y muestra el gasto y la orden para reanudar; retirar la restricción a `simulado` de T028 (FR-010, SC-006)
- [X] T035 [US2] Implementar la reanudación en `src/schema_agent/harness/runner.py` y `arnes run --run-id`: leer los turnos registrados, reconstruir el historial predicho de cada diálogo, continuar en el primer turno sin registro, permitir subir el límite; estados `interrupted` (Ctrl+C) y `stopped_error` reanudables (FR-013, R5)
- [X] T036 [US2] **(autora: requiere `GEMINI_API_KEY` en `../.env`)** Ejecutar `uv run arnes models`, elegir el modelo según R3 (estable, de menor coste, temperatura 0, razonamiento al mínimo), y registrar su nombre exacto y su precio con la URL oficial y la fecha en `config/precios.toml`; anotar la elección en `specs/002-mvp-arnes/research.md` (R3)

**Checkpoint**: US1 + US2 con control de coste y reanudación, probadas con el modelo simulado.

---

## Phase 5: User Story 3 - Verificar y reproducir las métricas (Priority: P3)

**Goal**: comprobación con las referencias como predicciones, recálculo desde el registro y muestra reproducible.

**Independent Test**: `arnes check-gold` da 100 %; `arnes metrics --run-id` reproduce el resumen; `arnes sample`
repetido da la misma muestra.

### Tests for User Story 3

- [X] T037 [P] [US3] Prueba de integración en `tests/integration/test_recompute.py`: tras una ejecución simulada, recalcular las métricas desde `turns.jsonl` da valores idénticos a `resumen.json` (SC-005, US3-2)

### Implementation for User Story 3

- [X] T038 [US3] Implementar `arnes check-gold` en `src/schema_agent/cli.py` sobre el adaptador (T016): evalúa las referencias de la muestra como predicciones, imprime QM, IM y EX y sale con código ≠ 0 si alguna no es 100 % (FR-009, SC-004)
- [X] T039 [US3] Implementar `arnes metrics --run-id` en `src/schema_agent/metrics/recompute.py` y `src/schema_agent/cli.py`: recalcula sin llamar al modelo y compara campo a campo con el resumen registrado; diferencias → salida ≠ 0 (FR-009, SC-005)
- [X] T040 [US3] Completar `arnes sample` para que, si la muestra ya existe, compruebe que la nueva selección es idéntica y falle si no (SC-005, US3-3)

**Checkpoint**: las cifras del arnés están verificadas y son reproducibles.

---

## Phase 6: User Story 4 - Revisar y lanzar ejecuciones desde una interfaz web local (Priority: P4)

**Goal**: `arnes ui` en `127.0.0.1` con las cuatro pantallas aprobadas (estructura R4, paleta Malva gris), que lee los
mismos registros y lanza `arnes run … --yes` como proceso aparte.

**Independent Test**: con una ejecución simulada registrada, recorrer lista → ejecución → diálogo comprobando que las
cifras coinciden con `resumen.json`; lanzar desde la interfaz con el modelo `simulado` y un límite bajo, ver el avance,
la detención por límite y la reanudación.

### Tests for User Story 4

- [X] T041 [P] [US4] Pruebas de rutas en `tests/integration/test_ui_routes.py` con `fastapi.testclient`: 200 en `/`, `/runs/{id}`, `/runs/{id}/dialogues/{i}`, `/new`; 404 para `run_id` o diálogo inexistente; 409 con enlace si hay una ejecución en curso; sin clave, lanzamiento desactivado con aviso; ninguna respuesta contiene el valor de `GEMINI_API_KEY` (contracts/ui.md, FR-020)
- [X] T042 [P] [US4] Prueba e2e en `tests/e2e/test_review.py` (Playwright, marcador `e2e`): recorrido lista → ejecución → diálogo; las cifras de QM, IM, EX, grupos de turno y coste coinciden con `resumen.json` (SC-008)
- [X] T043 [P] [US4] Prueba e2e en `tests/e2e/test_launch.py`: lanzar con el modelo `simulado` y un límite menor que la estimación; el avance se actualiza sin recargar; la ejecución se detiene por el límite; «Reanudar» con un límite mayor la completa sin repetir llamadas (SC-009, FR-018, FR-019)
- [X] T044 [P] [US4] Prueba e2e en `tests/e2e/test_visual.py`: capturas de las cuatro pantallas y de `/_componentes` en tema claro y oscuro, comparadas con imágenes de referencia en `tests/e2e/snapshots/`; las primeras referencias las aprueba la autora frente a `specs/002-mvp-arnes/ui/maquetas/` (FR-021)

### Implementation for User Story 4

- [X] T045 [US4] Crear la hoja de estilos en `src/schema_agent/ui/static/arnes.css`: variables de color de `specs/002-mvp-arnes/ui/sistema-diseno/tokens.json` (tema claro en `:root`, oscuro en `@media (prefers-color-scheme: dark)` y `[data-theme="dark"]`), familias, espaciado y `--content-max`, seguidas de `components/bundle.css` (clases `ar-*`) sin su `@import` de Google Fonts; Hanken Grotesk e IBM Plex Mono como archivos `woff2` en `src/schema_agent/ui/static/fonts/` con su licencia OFL y `@font-face` locales, para que la interfaz y las capturas no dependan de la red; el tema sigue la preferencia del sistema, sin selector (FR-021)
- [X] T046 [US4] Crear la app en `src/schema_agent/ui/app.py`: FastAPI con Jinja2, `static/` montado, lectura de `runs/` y `resultados/` mediante `runlog/store.py` (sin datos propios, FR-016), detección de la clave sin exponer su valor (FR-020), y manejadores 404/409
- [X] T047 [P] [US4] Crear la plantilla base `src/schema_agent/ui/templates/base.html` (`lang="es"`, `class="ar"`, HTMX, Cabecera y Pie) y los parciales de componentes en `src/schema_agent/ui/templates/componentes/` (`cabecera.html`, `pie.html`, `titular.html`, `etiqueta.html`, `boton.html`, `pestanas.html`, `fila_ejecucion.html`, `cifras.html`, `campo.html`, `estado.html`, `diff_sql.html`) según los README de `specs/002-mvp-arnes/ui/sistema-diseno/components/`
- [X] T048 [US4] Implementar `GET /?config=` en `src/schema_agent/ui/routes/runs.py` y `templates/ejecuciones.html`: titular con cuadrícula, pestañas «Todas», P, R, A, B1, B2, C (las no construidas desactivadas con su sprint en `title`), filas con estado, configuración, modelo, fecha, QM, IM, EX y coste; «Nueva ejecución» desactivada sin clave o con una ejecución en curso (US4-1, FR-017)
- [X] T049 [US4] Implementar la curva por grupo de turno como SVG generado en el servidor en `src/schema_agent/ui/chart.py` (QM en `accent`, EX discontinua en `muted`, rejilla `line`, escala 0–100 %, etiquetas 1, 2, 3, 4, > 4), con prueba unitaria en `tests/unit/test_chart.py` de que los puntos usan una sola escala (R10)
- [X] T050 [US4] Implementar `GET /runs/{run_id}` en `src/schema_agent/ui/routes/runs.py` y `templates/detalle.html`: titular sin cuadrícula con el id, banda de cifras IM, QM, EX y coste (estimado y real), curva y tabla por grupo con n, contadores de fallos, tabla de diálogos con marcas ✓/✗ por turno; bloque de avance si está en curso y de reanudación si está detenida (US4-2, FR-017)
- [X] T051 [US4] Implementar `GET /runs/{run_id}/dialogues/{index}` en `src/schema_agent/ui/routes/dialogues.py` y `templates/dialogo.html`: titular sin cuadrícula, anterior/siguiente, y por turno número, pregunta, QM y EX, SQL producido y de referencia con diferencias por palabras (`src/schema_agent/ui/diff.py`), resultado (≤ 100 filas) o error, *tokens* y coste (US4-3)
- [X] T052 [US4] Implementar `GET /new?config=` y `POST /estimate` (parcial) en `src/schema_agent/ui/routes/launch.py` y `templates/nueva.html`: pasos numerados 01 «Qué evaluar» (configuración preseleccionada desde la pestaña, muestra, modelo) y 02 «Límite de coste»; panel de coste estimado con la misma función que `arnes estimate`; botón «Lanzar ejecución» activo solo con límite y confirmación (US4-4, FR-018)
- [X] T053 [US4] Implementar `POST /runs` y `POST /runs/{run_id}/resume` en `src/schema_agent/ui/routes/launch.py` y el bloqueo en `src/schema_agent/runlog/lock.py`: validar límite y confirmación, crear `runs/.lock` (`run_id`, `pid`, `started_at`), lanzar `arnes run … --yes` como proceso aparte (sigue si se cierra la interfaz), liberar el bloqueo al terminar; un PID inexistente marca la ejecución `interrupted` (FR-018, RunLock)
- [X] T054 [US4] Implementar `GET /runs/{run_id}/progress` (parcial, `hx-trigger="every 2s"`) en `src/schema_agent/ui/routes/runs.py`: turnos completados / total, gasto / límite, estado; deja de consultar al terminar (FR-019, R10)
- [X] T055 [US4] Implementar `GET /_componentes` en `src/schema_agent/ui/routes/dev.py` y `templates/componentes.html`: cada parcial con datos de ejemplo, para T044 (FR-021)
- [X] T056 [US4] Implementar `arnes ui [--port 8000]` en `src/schema_agent/cli.py`: `uvicorn` solo en `127.0.0.1` (FR-016)

**Checkpoint**: las cuatro historias funcionan y se prueban sin el proveedor real.

---

## Phase 7: Polish & cross-cutting concerns

**Purpose**: comprobaciones transversales, validación real y cierre del sprint.

- [X] T057 [P] Prueba en `tests/unit/test_no_secrets.py`: ningún archivo de `runs/`, `resultados/` ni respuesta de la interfaz contiene el valor de la clave; `resultados/` no contiene rutas locales (FR-014, FR-015, FR-020)
- [X] T058 [P] Prueba en `tests/unit/test_run_metadata.py`: `run.json` y `resumen.json` contienen modelo, versión, fecha, decodificación (temperatura 0), semilla, muestra, huella del *prompt*, `eval_code`, coste por turno y `limitations` con la posible contaminación de SParC (FR-011, FR-012, SC-003; constitución, principio III)
- [X] T059 [P] Escribir `README.md` de `artefacto/` en español: instalación con `uv`, órdenes de contracts/cli.md, interfaz, datos externos y licencias (SParC CC BY-SA 4.0, código de evaluación Apache-2.0, HTMX BSD)
- [X] T060 Ejecutar `uv run pytest` (escenario 1 de quickstart.md) y corregir lo que falle
- [X] T061 Ejecutar los escenarios 2, 3 y 9 de quickstart.md (muestra, `check-gold`, `metrics`) y anotar en `specs/002-mvp-arnes/research.md` cuántas bases de la muestra necesitaron el complemento de claves foráneas (R8)
- [X] T062 Ejecutar `uv run pytest -m e2e` (escenario 13); la autora aprueba las capturas de referencia la primera vez
- [X] T063 [P] Revisar con `/simplify` y `/code-review` el código de `src/schema_agent/` y aplicar las correcciones aprobadas
- [X] T064 [P] Revisar la accesibilidad de las cuatro pantallas (foco visible, etiquetas de los campos, contraste en ambos temas) contra `specs/002-mvp-arnes/ui/sistema-diseno/README.md`
- [X] T065 Verificar que `artefacto/runs/` no se versiona (`git check-ignore`) y que solo `resultados/` entra en el commit (FR-015)
- [X] T066 Actualizar `specs/002-mvp-arnes/checklists/requirements.md` con el estado de cada FR y SC tras las pruebas
- [X] T067 **(autora: gasto real)** Ejecutar los escenarios 5 y 6 de quickstart.md con el modelo fijado en T036 y el límite en USD que fije la autora; comprobar SC-002, SC-003, SC-006 y SC-007
- [X] T068 **(autora: gasto real)** Ejecutar los escenarios 7, 8, 10, 11 y 12 de quickstart.md (interrupción y reanudación, límite bajo, historial predicho en el registro, interfaz con la ejecución real)
- [X] T070 Ajustar el *prompt* de P a la versión 2 (línea de formato estilo Spider: `JOIN`, sin alias de columnas) tras la ejecución exploratoria en la que el analizador de QM falló en 31 de 66 turnos; anotar en research.md (R9) (decisión de la autora, 2026-11-30)
- [X] T069 Cerrar el sprint S1: actualizar `../PLAN_FASES.md`, `../README.md` y el capítulo de metodología de `../latex/tesis/` (diseño del arnés y de P, con cifras tomadas de `resultados/` por *script*, y la posible contaminación de SParC declarada como limitación, principio III), en el commit de cierre

**Aplazado de la revisión de T063 (2026-12-01), para el sprint indicado (orden de sprints del 2026-12-01):**

| Sprint | Pendiente                                                                                                       |
|--------|-----------------------------------------------------------------------------------------------------------------|
| S3     | Interfaz común sin supuestos de P (`estimate_prompts`, `fingerprint`, `llm_client`) para `estimate` y `new_run`   |
| S3     | Inicio y reanudación de ejecuciones en `harness/runner.py`, fuera de `cli._run`, para que el agente los use        |
| S2 ✅  | Catálogo de configuraciones de la interfaz tomado del registro de `configs/`, no de `ui/views.py` (resuelto: 003 T010) |
| S3     | El gasto lo lleva solo la ejecución, no también el cliente (varias llamadas por turno)                            |
| S2 ✅  | Reanudar a mitad de diálogo reconstruye el estado interno de la configuración (resuelto: 003 T022, T026; T057) |
| S7     | Estimación guardada y reutilizada al lanzar; caché de los turnos leídos en las pantallas de detalle y diálogo     |

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (fase 1)**: sin dependencias.
- **Foundational (fase 2)**: depende de Setup; bloquea todas las historias. T017 (SC-004) debe pasar antes de seguir.
- **US1 (fase 3)**: depende de la fase 2.
- **US2 (fase 4)**: depende de US1 (amplía `runner.py`, `client.py` y `arnes run`). T036 puede hacerse en cualquier
  momento tras T015, cuando la autora tenga la clave.
- **US3 (fase 5)**: depende de la fase 2 (T038, T040) y de US1 para T037 y T039.
- **US4 (fase 6)**: depende de US1–US3 (lee sus registros y lanza `arnes run`); T045–T047 pueden empezar tras la fase 2.
- **Polish (fase 7)**: depende de todas las historias; T067–T068 dependen de T036.

### Within each user story

- Las pruebas se escriben primero y deben fallar antes de implementar.
- Entidades y funciones puras → conductor → órdenes de la CLI → interfaz.

### Parallel opportunities

- Setup: T002–T006 en paralelo tras T001.
- Foundational: T007–T012, T014, T015, T018 y T019 en paralelo; T013 tras T012; T016 tras T003 y T008; T017 tras T010 y T016; T020 tras T010 y T015 (`models` usa el cliente Gemini).
- US1: T021–T024 en paralelo; luego T025 → T026 → T027 → T028.
- US2: T029–T031 en paralelo.
- US4: T041–T044 en paralelo; T047 en paralelo con T045–T046.
- Polish: T057–T059, T063 y T064 en paralelo.

## Parallel Example: User Story 1

```text
T021 tests/unit/test_turn_input.py
T022 tests/unit/test_config_p.py
T023 tests/integration/test_run_p.py
T024 src/schema_agent/configs/prompts/p.txt
```

## Parallel Example: User Story 4

```text
T041 tests/integration/test_ui_routes.py
T042 tests/e2e/test_review.py
T043 tests/e2e/test_launch.py
T044 tests/e2e/test_visual.py
T047 src/schema_agent/ui/templates/base.html y componentes/
```

## Implementation Strategy

### MVP first (US1)

1. Fases 1 y 2, con la validación de la métrica oficial (T017) como primera puerta.
2. Fase 3 (US1) con el modelo simulado.
3. **Parar y validar**: ejecución simulada de extremo a extremo.

### Incremental delivery

1. US2: coste, límite y reanudación (aún simulado); T036 cuando la autora tenga la clave.
2. US3: comprobación y recálculo de métricas.
3. US4: interfaz sobre los mismos registros.
4. Fase 7: validación real con gasto (T067–T068), con el límite que fije la autora, y cierre del sprint (T069).

### Notes

- [P] = archivos distintos y sin dependencias pendientes.
- Un commit por tarea en `artefacto/`.
- Ninguna tarea llama al proveedor real salvo T036, T067 y T068.
- Ninguna cifra se escribe a mano: todo sale de `resultados/` o de la salida de las órdenes.
