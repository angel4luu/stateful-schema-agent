---
description: "Lista de tareas de la feature 005-esquemas-grandes"
---

# Tasks: Esquemas grandes (estado dentro del agente mínimo, *tokens* por turno con EX no inferior)

**Input**: documentos de diseño de `specs/005-esquemas-grandes/` (plan.md, spec.md, research.md R1–R10, data-model.md,
contracts/ (ampliacion, cli), quickstart.md).

**Prerequisites**: plan.md y spec.md (obligatorios); arnés de 002, A0 y C-min de 003, A-min y A-min + estado de 004,
`gate/stats.py`, muestras y grupos de 003 (`s2_grupos_s2026.json`, `s2_tuning_s2026_n225.json`,
`s2_confirmation_s2026_n364.json`).

**Tests**: incluidos (el plan los exige): `pytest` unitario y de integración con modelo simulado o guionizado, sin
llamadas al proveedor. Cada tarea de prueba se escribe primero y debe fallar antes de su tarea de implementación. Las
bases de juguete se crean en `tmp_path` con `sqlite3` (sin depender de la copia de SParC salvo en las pruebas marcadas
como de datos).

**Organización**: por historia de usuario, en el orden de prioridad de spec.md (US1 → US5). Rutas relativas a
`artefacto/` salvo las que empiezan por `../`.

**Commits**: uno por tarea en `artefacto/` (constitución 3.0.0), con la tarea marcada `[X]` en este archivo en el mismo
commit. El registro previo (T036) va en un commit propio **antes** de la primera ejecución de la confirmación. Los
documentos vivos (`PLAN_FASES.md`, `README.md`, `latex/tesis/`) se actualizan en el commit que cierra el sprint (T049).

**Tareas que requieren a la autora**: T026, T028, T038 y T043 (límite en USD y gasto real), T030 (decisión de FR-010), 
T034 (potencia y, si < 80 %, decisión de R7), T036 (aprobación del registro previo), T041 (descarga de EHR-SeqSQL). El
resto se ejecuta sin clave ni gasto.

**Calidad en cada tarea de código**: `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` (estricto en
`state/`, `context/`, `gate/`, `agentic/`, `factorial/`, `scale/` y `external/`) sin errores y `uv run pytest` en verde.

**Invariantes de todas las tareas**: no cambian `config/estado.toml` (salvo la iteración autorizada en T030),
`src/schema_agent/configs/prompts/`, `src/schema_agent/agentic/prompts/`, `configs/a0.py`, `configs/stateful.py`,
`gate/` ni las muestras de 003 y 004; la copia de SParC no se modifica; ninguna tarea usa SParC *dev* ni el grupo de
rescate; los datos de EHR-SeqSQL no se versionan; ninguna cifra se escribe a mano.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes).
- **[Story]**: historia de usuario a la que pertenece (US1–US5).

---

## Phase 1: Setup

**Purpose**: esqueleto de los paquetes nuevos y configuración de calidad.

- [X] T001 Crear `src/schema_agent/scale/__init__.py` y `src/schema_agent/external/__init__.py` (docstring en español con el propósito de cada paquete y la referencia a `specs/005-esquemas-grandes/plan.md`), y añadir `scale` y `external` a la lista de módulos de `mypy --strict` en `pyproject.toml`
- [X] T002 [P] Añadir a `../.gitignore` (si no los cubre ya `datos_externos/`) las rutas `datos_externos/sparc_ampliado/` y `datos_externos/ehrseqsql/`, y crear `resultados/ampliacion/.gitkeep`, `resultados/escala/.gitkeep` y `resultados/ehrseqsql/.gitkeep`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: niveles, resolución de la raíz de datos y su paso a todas las piezas que leen el esquema (R1, R2). Bloquea
todas las historias.

- [X] T003 [P] Prueba `tests/unit/test_scale_levels.py`: `Level` es `StrEnum` con `original | n20 | n50 | n100`; `total_tables(n20) == 20`, `n50 → 50`, `n100 → 100`, `original` sin total; `data_root(Level.original)` es la copia de SParC y `data_root(Level.n100)` es `datos_externos/sparc_ampliado/n100`; un nivel desconocido es un error
- [X] T004 Implementar `Level`, `total_tables()` y `data_root()` en `src/schema_agent/scale/levels.py` (R1)
- [X] T005 Prueba `tests/unit/test_root_injection.py`: con una raíz de juguete en `tmp_path` (dos bases, `tables.json` propio), `get_config("C-min", …)` y `get_config("A-min-estado", …)` construidos con la raíz leen el esquema de esa raíz (no la de SParC), y el extractor de `AgenticConfig` usa `self.root` (R2); con la raíz por defecto, el *prompt* de un turno guionizado de S3 es idéntico byte a byte al registrado (regresión)
- [X] T006 Pasar la raíz al extractor en `src/schema_agent/agentic/config.py` (`get_schema(db_id, self.root)`) y permitir que la fábrica de configuraciones reciba `root` y lo inyecte como `schema_of=partial(get_schema, root=root)` en C-min y `root=` en `AgenticConfig`, en `src/schema_agent/configs/base.py` y `src/schema_agent/agentic/config.py`, sin cambiar `configs/a0.py` ni `configs/stateful.py`
- [X] T007 Prueba `tests/unit/test_cli_level.py`: `run`, `estimate`, `metrics` y `check-gold` aceptan `--level` y `--data-root` (excluyentes); `run.json` guarda `level` y `tables_sha256`; reanudar una ejecución con otra raíz o huella es un error con salida ≠ 0
- [X] T008 Añadir `--level`/`--data-root` a `run`, `estimate`, `metrics` y `check-gold` en `src/schema_agent/cli.py`, resolviendo la raíz con `scale.levels.data_root()` y pasándola al ejecutor, `get_schema`, `OfficialMetrics`, la estimación y la fábrica (T006); `estimate` informa además el número medio de tablas y columnas del esquema por turno y nivel; guardar `level` y `tables_sha256` en `run.json` (`src/schema_agent/harness/runner.py`) y negar la reanudación si no coinciden
- [X] T009 Prueba y cambio (después de T008, mismo `runner.py`): el registro de turno añade `details["schema_size"] = {"tables": int, "columns": int}` del esquema que recibió la generación (completo en A0/A-min; subesquema en C-min/A-min + estado), en `tests/unit/test_schema_size.py` y `src/schema_agent/harness/runner.py` (FR-007; R5)

**Checkpoint**: el arnés ejecuta cualquier configuración sobre una raíz distinta y lo registra.

---

## Phase 3: User Story 1 - Construir las bases ampliadas y comprobarlas sin modelo (Priority: P1) 🎯 MVP

**Goal**: tres raíces (n20, n50, n100) con distracciones prefijadas, anidadas y con semilla, y SQL de referencia con el
mismo resultado (FR-001–FR-004).

**Independent Test**: `arnes enlarge` sobre las bases de la muestra de ajuste; `comprobacion.json` con 0 diferencias;
reconstruir da las mismas huellas; `check-gold --level n100` al 100 %; ejecución simulada de las cuatro configuraciones.

### Tests for User Story 1 ⚠️

- [X] T010 [P] [US1] Prueba `tests/unit/test_distractor_plan.py`: `distractor_order(target, pool, seed=2026)` es determinista, excluye la base destino y cualquier base fuera de `pool` ("Bases de los grupos de ajuste y confirmación, sin el destino ni rescate"), no depende del nivel, y `take(level)` del nivel mayor contiene el del menor (anidado); si la base ya alcanza el total, `take` es vacío
- [X] T011 [P] [US1] Prueba `tests/unit/test_enlarge_ddl.py`: `prefixed("concert_singer", "Singer") == "concert_singer__singer"`; `rewrite_ddl` renombra la tabla y las tablas referidas por sus claves foráneas, elimina las claves hacia tablas no incluidas, y no crea ninguna hacia tablas originales; colisión de nombres → error
- [X] T012 [P] [US1] Prueba `tests/unit/test_enlarge_tables_json.py`: `extend_tables_entry` añade tablas, columnas, tipos y claves foráneas con los índices coherentes del formato de Spider (`column_names[i][0]` apunta a la tabla correcta, `foreign_keys` y `primary_keys` reindexados), y `build_foreign_key_map_from_json` de la evaluación oficial lo carga sin error
- [X] T013 [P] [US1] Prueba `tests/unit/test_gold_check.py`: `same_result(a, b, ordered)` compara como la EX oficial (multiconjunto sin `ORDER BY`, lista con `ORDER BY`); `GoldCheck` sobre una base de juguete y su ampliada da `mismatches == 0` y guarda recuentos y huellas, ninguna fila
- [X] T014 [P] [US1] Prueba de integración `tests/integration/test_enlarge_build.py`: `SchemaEnlarger.build(level)` sobre dos bases de juguete escribe la raíz (estructura de [contracts/ampliacion.md](contracts/ampliacion.md)), copia datos con el tope de 10 000 filas y anota las truncadas, conserva intactas las tablas originales (mismo DDL y mismos datos), es atómica (un fallo no deja raíz parcial), reconstruir da las mismas huellas y sobrescribir una raíz con otra huella es un error

### Implementation for User Story 1

- [X] T015 [US1] Implementar `DistractorPlan`, `distractor_order()` y `take()` en `src/schema_agent/scale/enlarge.py` (R3, pasos 1–3; el *pool* se lee de `resultados/muestras/s2_grupos_s2026.json`: grupos `tuning` y `confirmation`)
- [X] T016 [US1] Implementar `prefixed()`, `rewrite_ddl()` (con `sqlglot`) y `extend_tables_entry()` en `src/schema_agent/scale/enlarge.py` (R3, pasos 3, 4 y 6)
- [X] T017 [US1] Implementar `EnlargedDb` y `SchemaEnlarger.build(level, db_ids)` en `src/schema_agent/scale/enlarge.py`: copia de la base, `ATTACH` + `INSERT … SELECT` con tope de 10 000 filas por `rowid`, `tables.json` ampliado, enlaces a `train.json`/`dev.json`, manifiesto con `sqlite_sha256`, escritura atómica (R3, paso 5)
- [X] T018 [US1] Implementar `same_result()`, `GoldCheck` y `GoldCheckReport` en `src/schema_agent/scale/goldcheck.py` (R4); la ejecución usa `harness/sql_exec.execute` en solo lectura
- [X] T019 [US1] Orden `arnes enlarge --level {n20,n50,n100} [--check-only]` en `src/schema_agent/cli.py` (contracts/cli.md): construye las bases de **todas** las bases de los grupos de ajuste y confirmación (91; `s2_grupos_s2026.json`), ejecuta la comprobación sobre todos los diálogos de *train* de esas bases, escribe `resultados/ampliacion/<nivel>/{manifiesto,comprobacion}.json` y sale con error si hay alguna diferencia
- [X] T020 [US1] Prueba de integración `tests/integration/test_scale_configs.py`: sobre una raíz ampliada de juguete, A0, C-min, A-min y A-min-estado con el modelo guionizado terminan; A0/A-min reciben todas las tablas (`schema_size`), C-min/A-min-estado el subesquema; procedencia del estado 100 %; `OfficialMetrics` con la raíz evalúa un SQL que usa una distracción sin error
- [X] T021 [US1] Construir los tres niveles una sola vez para las 91 bases: `uv run arnes enlarge --level n20|n50|n100`; `uv run arnes check-gold --level <nivel> --sample resultados/muestras/s2_tuning_s2026_n225.json` al 100 % en cada nivel; repetir `enlarge` y comprobar huellas idénticas; versionar `resultados/ampliacion/` (SC-001, SC-002)

**Checkpoint**: US1 completa; las raíces de ajuste existen y están comprobadas.

---

## Phase 4: User Story 2 - Estimar en el grupo de ajuste por nivel de ampliación (Priority: P2)

**Goal**: informe por nivel con las cuatro configuraciones, la razón de *tokens* con intervalo y la decisión de FR-010
(FR-007–FR-011).

**Independent Test**: `arnes scale-report` sobre registros simulados reproduce cifras conocidas; con las ejecuciones
reales, el informe contiene las medidas de FR-009 en cada nivel.

### Tests for User Story 2 ⚠️

- [X] T022 [P] [US2] Prueba `tests/unit/test_token_ratio.py`: `token_ratio` = Σ tokens(A-min + estado) / Σ tokens(A-min) sobre los mismos turnos; `TokenRatioBootstrap` (10 000 réplicas, semilla 2026, remuestreo de diálogos) da el intervalo de la razón y de ΔEX t ≥ 2 en el **mismo** remuestreo; registros desemparejados (otra muestra u otro nivel) → error
- [X] T023 [P] [US2] Prueba `tests/unit/test_scale_report.py`: `ScaleEstimator` con registros sintéticos de las cuatro configuraciones da EX t ≥ 2, QM, IM, coste y llamadas por turno, *tokens* de entrada por turno, tasa de corrección, turnos con distracciones (SQL que nombra una tabla `<db>__<tabla>`), G1(b), procedencia y `fr010 = True` si G1(b) < 95 % en algún nivel

### Implementation for User Story 2

- [X] T024 [US2] Implementar `token_ratio()` y `TokenRatioBootstrap` en `src/schema_agent/scale/ratio.py`, reutilizando `Interval` y los percentiles de `gate/stats.py` sin modificarlo (R5)
- [X] T025 [US2] Implementar `ScaleEstimate` y `ScaleEstimator` en `src/schema_agent/scale/report.py` (JSON + Markdown), con G1(b) y procedencia de `gate/g1.py` y `factorial/` llamados con `partial(get_schema, root=…)`, y la orden `arnes scale-report --level <nivel> --runs <A0> <C-min> <A-min> <A-min-estado>` en `src/schema_agent/cli.py` → `resultados/escala/<id>/informe.{json,md}`
- [X] T026 [US2] Estimar el coste: `uv run arnes estimate --level <nivel> --config <c> --sample resultados/muestras/s2_tuning_s2026_n225.json --model gemini-2.5-flash-lite` para las 12 combinaciones; presentar la tabla a la autora y obtener el límite en USD de cada ejecución (FR-017)
- [X] T027 [US2] Humo con gasto mínimo: 3 diálogos de la muestra de ajuste en n100 con A-min y A-min-estado (límite de la autora), comprobar `schema_size`, *tokens* por turno y procedencia en los registros; anotar el gasto en `research.md` («Ejecuciones»)
- [x] T028 [US2] Ejecutar A0, C-min, A-min y A-min-estado en n20, n50 y n100 sobre `s2_tuning_s2026_n225.json` (`arnes run --level …`), con el límite de T026; versionar los `resumen.json`; anotar gasto real
- [x] T029 [US2] `arnes scale-report` en los tres niveles; versionar `resultados/escala/`; anotar en `research.md` (R11, «Informe de ajuste por nivel») la razón de *tokens* y ΔEX con intervalo por nivel, G1(b) y la decisión de FR-010
- [x] T030 [US2] Decisión de FR-010 con la autora: si G1(b) ≥ 95 % en todos los niveles, se mantienen los candidatos léxicos (anotar y saltar a la fase 5); si no, anotar la iteración en `research.md` antes de ejecutarla (variante (a): K = 5 en `config/estado.toml`, o (b) *embeddings*; R6)
- [x] T031 [US2] (no aplica: T030 mantiene los candidatos léxicos) Solo si T030 autoriza la iteración: implementarla (si es (b), `src/schema_agent/context/candidates_embed.py` con su prueba `tests/unit/test_candidates_embed.py`, vectores por API y en caché por nivel), reejecutar A-min-estado en los tres niveles y regenerar los informes; C-min se conserva con los candidatos de 003 como referencia histórica y así se anota; anotar resultado y gasto

**Checkpoint**: US2 completa; variabilidad y recuerdo medidos; candidatos congelados para la confirmación.

---

## Phase 5: User Story 3 - Registro previo y compuerta en el grupo de confirmación (Priority: P3)

**Goal**: veredicto con registro previo en n100 (FR-012–FR-014).

**Independent Test**: el commit del registro previo precede a la primera ejecución de confirmación; `efficiency-gate`
nombra cada criterio con su resultado.

### Tests for User Story 3 ⚠️

- [x] T032 [P] [US3] Prueba `tests/unit/test_cli_sample_exclude.py`: `arnes sample --group confirmation --exclude resultados/muestras/s2_confirmation_s2026_n364.json --n <n> --seed 2026` no contiene ningún diálogo excluido ni de los grupos de rescate o *dev*, es determinista y falla si `n` supera la capacidad restante
- [x] T033 [P] [US3] Prueba `tests/unit/test_efficiency_gate.py`: `EfficiencyGate` pasa solo si `r_sup < 1 − reducción` (0,70), `ΔEX_inf > −δ` (−2 pp), G1(b) ≥ 95 % y procedencia 100 %; en los bordes (r_sup = 0,70; ΔEX_inf = −2,0) falla; con un registro previo no versionado o modificado → error; el informe da cada criterio con valor y resultado y el veredicto `pass | fail`

### Implementation for User Story 3

- [x] T034a [P] [US3] Prueba `tests/unit/test_power_efficiency.py`: con registros sintéticos de A-min y A-min-estado, `arnes power --metric token-ratio-ex` da la potencia conjunta de `r_sup < 0,70` y `ΔEX_inf > −2 pp` para una lista de n, es monótona en n, determinista con la semilla 2026 y respeta la capacidad restante
- [x] T034 [US3] Ampliar `arnes sample` con `--exclude` (`src/schema_agent/data/sample.py`, `src/schema_agent/cli.py`) y `arnes power` con `--metric token-ratio-ex --runs <A-min> <A-min-estado> --delta 2 --min-reduction 0.30` (potencia de las dos condiciones con la variabilidad del ajuste en n100); calcular la potencia con la capacidad restante y presentarla a la autora; si < 80 %, la autora decide según R7 (aceptar y declarar, o enmendar FR-013) y se anota en `research.md`
- [x] T035 [US3] Implementar `EfficiencyGate` y `EfficiencyGateReport` en `src/schema_agent/scale/gate.py` y la orden `arnes efficiency-gate --runs <A-min> <A-min-estado> --prereg <ruta>` en `src/schema_agent/cli.py` → `resultados/compuerta/s4_<id>/`; `arnes run --prereg` acepta `specs/005-esquemas-grandes/preregistro.md`
- [x] T036 [US3] Redactar `specs/005-esquemas-grandes/preregistro.md` (nivel n100, δ = 2 pp, reducción mínima 30 %, n y potencia de T034, semilla 2026, ruta y huella de la muestra, configuraciones y candidatos congelados, umbrales de G1(b) y procedencia, sin segunda ronda); aprobación de la autora; **commit propio**
- [x] T037 [US3] Escribir la muestra de confirmación con `arnes sample --group confirmation --exclude … --n <n del registro> --seed 2026` y comprobar `check-gold --level n100` al 100 % sobre ella (n100 ya contiene sus bases desde T021; no se reconstruye)
- [x] T038 [US3] `arnes estimate` y, con el límite de la autora, `arnes run --prereg specs/005-esquemas-grandes/preregistro.md --level n100` de A-min y A-min-estado; versionar los resúmenes; anotar gasto real
- [x] T039 [US3] `arnes efficiency-gate`; versionar `resultados/compuerta/s4_<id>/`; anotar el veredicto en `research.md` (R12) sin cambiar criterios ni repetir ronda (SC-004)

**Checkpoint**: US3 completa; veredicto de la compuerta en n100.

---

## Phase 5b: Exploración posterior a la compuerta (decisión de la autora, 2026-12-03; sin veredicto)

**Goal**: comprobar fuera de muestra si la pérdida de EX t ≥ 2 de A-min-estado desaparece cuando la corrección recibe el
esquema completo (R12, análisis posterior), antes de llevar el cambio al agente completo de S5. No cambia el veredicto
de la compuerta ni sustituye a la evaluación de H1 en SParC *dev*.

- [x] T050 [US3] `arnes loss-analysis` (posthoc/losses.py, con prueba) y análisis posterior de la confirmación (R12)
- [x] T051 [US3] Configuración A-min-estado-esq (`agentic/expanded.py`, con prueba): generación de A-min-estado y
  corrección con el *prompt* de A0 (esquema completo); A-min y A-min-estado sin cambios
- [x] T052 [US3] `arnes enlarge --level n100 --targets rescue`: raíz aparte para las 49 bases del grupo de rescate (no
  vistas) con las mismas bases fuente; comprobación del SQL de referencia; muestra del grupo de rescate (tamaño en T053)
- [x] T053 [US3] Plan y criterios descriptivos en research.md (R13) antes de ejecutar; `estimate` y límites de la autora
- [x] T054 [US3] Ejecuciones de A-min y A-min-estado-esq en la raíz de rescate; versionar resúmenes; anotar gasto
- [x] T055 [US3] Razón de *tokens*, ΔEX t ≥ 2 (mismo *bootstrap*) y `loss-analysis`; anotar en R13 tal como salen

- [x] T056 [US3] `arnes recall-replay` y configuración `A-min-estado-amp` (profundidad 2, 5 candidatas) con sus
  pruebas; plan y lectura en R14 antes de ejecutar
- [x] T057 [US3] Ejecución de `A-min-estado-amp` en la muestra de ajuste n100 con límite 0,50 USD
- [x] T058 [US3] `loss-analysis` frente a la ejecución de A-min del ajuste; resultado y decisión en R14
- [x] T059 [US3] Candidatas por *embeddings* (`posthoc/embeddings.py`) y `recall-replay --embed`, con pruebas (R15)
- [x] T060 [US3] Reproducción en ajuste, confirmación y rescate (límite 0,10 USD) y lectura de R15
- [x] T061 [US3] Configuración `A-min-estado-emb` (candidatas E1 y escalado a A-min) con pruebas (R16)
- [x] T062 [US3] Ejecución en la muestra de ajuste n100 (límite 0,50 USD) y lectura de R16
- [x] T063 [US3] Configuración `A-min-estado-col` (instrucción que conserva columnas) con pruebas (R18)
- [x] T064 [US3] Ejecución en la muestra de ajuste n100 (límite 0,50 USD) y lectura de R18
- [x] T065 [US3] A-min-estado-col en confirmación y rescate (límite 3,00 USD) y lectura de R19
- [x] T066 [US3] Decisión R20: sin confirmación adicional en S4; *dev* reservado a S8; A-min-estado-col pasa a S5
- [x] T067 [US3] Gate R21 de A-min-estado-col en CoSQL train ampliado (registro previo, límites 4,00 + 2,00 USD): superado
- [x] T068 [US3] Análisis posterior de R21 y decisión R22: sin nueva variante; herencia sobrante → S5

## Phase 6: User Story 4 - Ejecución exploratoria en EHR-SeqSQL (Priority: P4)

**Goal**: cifras agregadas de A-min y A-min + estado en un esquema clínico de 17 tablas (R23), sin veredicto (FR-015, FR-016).

**Independent Test**: lo versionado contiene solo agregados y procedencia.

- [x] T040 [P] [US4] Prueba `tests/unit/test_ehrseqsql_adapter.py` con un fichero sintético con la forma de EHR-SeqSQL: el adaptador produce `dev.json` con `database_id`, `interaction`, `utterance` y `query`, excluye y cuenta los turnos sin SQL o sin respuesta, genera `tables.json` desde la base, toma 150 interacciones con semilla 2026 y escribe `Provenance` (`source_url`, `retrieved_at`, `files` con SHA-256, `excluded_turns`, `parser_rate`) — hecho: la raíz usa `train.json` (no `dev.json`) para no confundirla con el dev de SParC; `parser_rate` va en R23, no en la procedencia; prueba extra de `score_ex` (R23)
- [x] T041 [US4] Con la autora: descargar el repositorio de EHR-SeqSQL y `mimic_iii.sqlite` de EHRSQL a `datos_externos/ehrseqsql/` (R9); si exige acceso acreditado o falla, anotar en `research.md` que US4 se omite y saltar a la fase 7 — hecho 2026-12-07, sin acceso acreditado (R23)
- [x] T042 [US4] Implementar el adaptador en `src/schema_agent/external/ehrseqsql.py` y la orden `arnes ehrseqsql-import --src <ruta> --out <raíz> --split test --n 150 --seed 2026` en `src/schema_agent/cli.py`; ejecutar `arnes parser-check` sobre la raíz (si < 95 %, solo EX) — hecho: el analizador oficial no lee el SQL de EHR-SeqSQL (40,4 % con la referencia), así que solo EX con `score_ex`; analizador del estado 99,91 % (R23)
- [x] T043 [US4] `arnes estimate` y, con el límite de la autora, `arnes run --data-root <raíz>` de A-min y A-min-estado; escribir solo `resultados/ehrseqsql/<id>/resumen_agregado.json` (EX y *tokens* por turno con intervalo, etiqueta exploratoria) y `procedencia.json`; comprobar con `git status` que no hay preguntas, SQL ni filas versionadas (SC-007); anotar gasto — hecho con Ag (A-min) y Ag+E2 (A-min-estado-col) en lugar de A-min-estado; 0,3665 USD; `git status` sin preguntas, SQL ni filas (R23)

**Checkpoint**: US4 completa u omitida y declarada.

---

## Phase 7: User Story 5 - Cierre del sprint y documentos vivos (Priority: P5)

**Goal**: §4.5 de la tesis con macros, `README.md` y `PLAN_FASES.md` al día (SC-008).

**Independent Test**: `make cifras-s4 && make tesis` sin referencias indefinidas y macros idénticas al repetir.

- [x] T044 [US5] `../analysis/src/tesis/cifras_s4.py` (macros `\sCuatro…`, prefijo y helpers `dec`/`signo` como `cifras_s3.py`): parámetros de diseño leídos del registro previo y de `scale/levels.py` (niveles 20/50/100, δ, reducción mínima, umbral de la razón, umbral de G1(b)), niveles y tamaños reales del manifiesto, comprobación, métricas por configuración y nivel, razón de *tokens* y ΔEX con intervalo, FR-010, registro previo (δ, reducción, n, potencia), resultado de cada criterio, EHR-SeqSQL agregado (si existe) y gasto total; regla `make cifras-s4` en `../Makefile`; `\input{cifras_s4}` en `../latex/tesis/main.tex` — hecho: 123 macros; parámetros de diseño de `scale/levels.py` y del informe de la compuerta; gasto desde la tabla «Ejecuciones» de `research.md`
- [x] T045 [P] [US5] `../analysis/src/tesis/figura_escala.py`: *tokens* de entrada por turno y EX t ≥ 2 por nivel y configuración con el estilo común (`analysis/src/figs/estilo.py`) → `../latex/tesis/figuras/escala_tokens_ex.pdf`; incluida en `make cifras-s4` — hecho: `escala_tokens_ex.pdf` (D, D+E, Ag, Ag+E1), reproducible byte a byte; en la §4.3.3
- [x] T046 [US5] Redactar la §4.5 en `../latex/tesis/capitulos/05-implementacion.tex` y sustituir por las macros de diseño de T044 las cifras escritas a mano en `../latex/tesis/capitulos/02-planteamiento.tex` (hipótesis, variables, muestra) y en la §4.5 (principio V; hallazgo D1 de `speckit-analyze`): bases ampliadas y comprobación, estimación por nivel, decisión de FR-010, registro previo y compuerta, EHR-SeqSQL, limitaciones (potencia, distracciones sintéticas, licencia de EHR-SeqSQL); estilo impersonal — hecho en la §4.3.3 (no §4.5: S2–S4 son las tres iteraciones del MVP); cifras de diseño de los cap. I y IV con macros; potencia y gasto en el anexo D; limitaciones añadidas

---

## Phase 8: Polish & Cross-Cutting Concerns

- [x] T047 [P] `artefacto/README.md`: sección «Esquemas grandes (S4)» (cómo construir los niveles, ejecutar por nivel, informe y compuerta) y filas de `resultados/{ampliacion,escala,ehrseqsql}/` en «Salidas»; `contracts/cli.md` actualizado si alguna orden cambió — hecho; `contracts/cli.md` con `--retrieved-at`
- [x] T048 Validar `quickstart.md` sin gasto (calidad completa, reconstrucción de niveles con huellas idénticas, `check-gold`, informes regenerados idénticos desde los registros, `make cifras-s4` sin cambios) y anotar el resultado en `quickstart.md` — hecho; resultado en `quickstart.md`
- [x] T049 Cierre del sprint: `checklists/requirements.md` con la tabla de cumplimiento de SC-001–SC-008; `../README.md` (estado, `make cifras-s4`); `../PLAN_FASES.md` (fila 18 ✅, registro, próximos pasos: S5 · 006-agente); `make tesis` sin referencias indefinidas; un commit con los documentos vivos — hecho; tabla de cumplimiento en `checklists/requirements.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** → **US1 (3)** → **US2 (4)** → **US3 (5)** → **US5 (7)** → **Polish (8)**.
- **US4 (6)** depende solo de la fase 2 y de A-min/A-min-estado; puede hacerse en paralelo con US2–US3 (otros archivos y
  otra raíz), pero su gasto se aprueba por separado.
- US3 depende del informe de US2 (variabilidad para la potencia y candidatos congelados tras T030/T031).

### Within Each User Story

- Las pruebas se escriben primero y fallan antes de su implementación.
- Funciones puras → objetos con efectos → orden de la CLI → ejecución con datos reales.
- Las ejecuciones con gasto solo tras `arnes estimate` y el límite de la autora.

### Parallel Opportunities

- T002 con T001; T003, T005 y T007 entre sí (pruebas en archivos distintos); T009 después de T008.
- En US1, T010–T014 en paralelo; T015–T016 antes de T017.
- En US2, T022 y T023 en paralelo.
- En US3, T032, T033 y T034a en paralelo.
- T040 (US4) en cualquier momento tras la fase 2; T045 en paralelo con T044.

---

## Parallel Example: User Story 1

```bash
# Pruebas de US1 en paralelo (archivos distintos):
Task: "T010 tests/unit/test_distractor_plan.py"
Task: "T011 tests/unit/test_enlarge_ddl.py"
Task: "T012 tests/unit/test_enlarge_tables_json.py"
Task: "T013 tests/unit/test_gold_check.py"
Task: "T014 tests/integration/test_enlarge_build.py"
```

## Parallel Example: User Story 3

```bash
Task: "T032 tests/unit/test_cli_sample_exclude.py"
Task: "T033 tests/unit/test_efficiency_gate.py"
```

---

## Implementation Strategy

### MVP first (US1)

Fases 1–3: raíces ampliadas comprobadas y las cuatro configuraciones ejecutables sobre ellas con el modelo simulado, sin
gasto. Es el punto de parada natural para revisar con la autora antes de gastar.

### Incremental delivery

1. US1 (sin gasto) → revisión.
2. US2 (≈ 3 USD) → decisión de FR-010 y potencia.
3. US3 (≈ 3–3,5 USD) con registro previo → veredicto.
4. US4 (≈ 0,3 USD, opcional según la descarga).
5. US5 y cierre.

### Notes

- Las cifras de coste son de planificación (R8); las reales las da `arnes estimate`.
- Si la potencia de T034 queda por debajo del 80 %, no se escribe el registro previo hasta que la autora decida.
- Toda anotación de ejecución va a `research.md` con su gasto real y a `PLAN_FASES.md` al cerrar.
