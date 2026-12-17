---
description: "Lista de tareas de la feature 003-mvp-estado"
---

# Tasks: Prueba de concepto del estado explícito del esquema, con compuerta

**Input**: documentos de diseño de `specs/003-mvp-estado/` (plan.md, spec.md, research.md R1–R13, data-model.md,
contracts/ (estado, configuracion, cli), quickstart.md).

**Prerequisites**: plan.md y spec.md (obligatorios); arnés, P v2 e interfaz de S1 (`specs/002-mvp-arnes/`).

**Tests**: incluidos, porque el plan los exige (sección *Testing*): `pytest` unitario y de integración con el modelo
`simulado`, sin llamadas al proveedor; una prueba e2e para las pestañas de la interfaz.

**Organización**: por historia de usuario, en el orden de prioridad de spec.md (US1 → US4). Rutas relativas a
`artefacto/` salvo las que empiezan por `../`.

**Commits**: uno por tarea en `artefacto/` (constitución 2.1.0). Además, cada iteración de ajuste (T033–T036) y el
registro previo (T048) se versionan **antes** de la ejecución que gobiernan (SC-004). Los documentos vivos
(`PLAN_FASES.md`, `README.md`, `latex/tesis/`) se actualizan en el commit que cierra el sprint (T060).

**Tareas que requieren a la autora**: T032–T036 y T049, T053 (límite en USD y gasto real), T044 (elección del segundo
modelo), T048 (aprobación del registro previo), T051 (decisión de la compuerta y, si procede, rescate). El resto se
ejecuta sin clave ni gasto.

**Invariantes de todas las tareas**: el texto de `src/schema_agent/configs/prompts/p.txt` (P v2) no cambia; el estado
solo se deriva del SQL predicho; ninguna tarea usa SParC dev; ninguna cifra se escribe a mano.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes).
- **[Story]**: historia de usuario a la que pertenece (US1–US4).

---

## Phase 1: Setup

**Purpose**: dependencia nueva, parámetros del ajuste y ampliación compatible de los modelos de S1.

- [X] T001 Añadir `sqlglot` (MIT) a las dependencias y `ruff` y `mypy` a las de desarrollo con `uv add` en `pyproject.toml` y `uv.lock` (versiones fijadas en el lock); configurar en `pyproject.toml` `[tool.ruff]` (*lint* y formato, longitud de línea 120) y `[tool.mypy]` con `strict = true` para `schema_agent.state`, `schema_agent.context` y `schema_agent.gate` (R1, R14)
- [X] T002 [P] Crear `src/schema_agent/state/types.py` con los `StrEnum` de data-model.md (`Role`, `ItemKind`, `ParseStatus`, `TableOrigin`, `Fallback`), `config/estado.toml` con los valores de la iteración 0 (StateParams: `theta = 2`, `render_variant = "lists_v0"`, `instruction` = la línea de R4, `fields = ["tables", "columns", "values", "joins"]`, `neighbour_depth = 1`, `candidates_k = 3`, `fallback = "full_schema"`) y `src/schema_agent/state/params.py` con `StateParams` (objeto de valor inmutable con `sha256` del archivo y `load(path)` como `@classmethod`; valida `theta ∈ {1, 2, 3}`, `neighbour_depth ∈ {1, 2}`, `candidates_k ∈ {2, 3, 5}`, `fallback ∈ Fallback`) y su prueba en `tests/unit/test_params.py`
- [X] T003 [P] Ampliar `src/schema_agent/models.py`: `ConfigOutput.details: dict` (vacío por defecto), `Run.params_sha256: str = ""` y `Run.prereg: dict` (vacío por defecto; `{path, sha256, commit}`); prueba en `tests/unit/test_models_compat.py` de que los `turns.jsonl` y `run.json` de S1 se siguen cargando (R9)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: `DbSchema`, extracción de elementos y estado como objetos inmutables (R14): los usan todas las historias y S4 (contracts/estado.md).

**⚠️ CRITICAL**: ninguna historia empieza antes de que T009 (SC-002) pase.

- [X] T004 [P] Prueba unitaria en `tests/unit/test_elements.py` para `SqlElementExtractor.extract` (R2): alias resueltos; subconsultas y operandos de `UNION`/`INTERSECT`/`EXCEPT`; roles `select` (también dentro de agregados), `filter` (`WHERE`, `HAVING`), `group`, `order`, varios roles por columna; `*` no es columna; columnas de `ON` solo como unión; valores con `=`, `!=`, `<`, `>`, `<=`, `>=`, `LIKE`, `IN` con literales y `BETWEEN`, literal normalizado, sin valor si se compara con una subconsulta; unión como par canónico; literal entre comillas dobles convertido salvo que coincida con un nombre de la base; `parse_status` `"ok" | "unparseable" | "empty"` sin lanzar excepciones; invariante «toda columna, valor o unión pertenece a una tabla de `tables`»
- [X] T005 [P] Prueba unitaria en `tests/unit/test_state.py` para `SchemaState.apply` y `StateTracker.replay` (R3, 001): añadir (origen = turno, edad 0), conservar (edad 0, roles del último SQL), envejecer, retirar con edad > θ para θ ∈ {1, 2, 3}, reinicio cuando el SQL no comparte tablas con un estado no vacío, SQL no analizable sin cambios y traza `unparseable`, SQL vacío, retirada en cascada de columnas, valores y uniones de una tabla retirada, `apply` no modifica el estado receptor (inmutabilidad), y reproducibilidad (dos construcciones con la misma historia dan la misma serialización de estado y trazas, SC-001); casos de aceptación 1–3 de US1
- [X] T006 Sustituir `SchemaDDL` por el objeto de valor `DbSchema` en `src/schema_agent/data/schema.py` (único módulo de esquema; data-model.md): conserva `db_id`, `ddl` y `fk_complement` de S1 y añade `tables`, `columns`, `foreign_keys`, `neighbours(tables, depth)` y `ddl_for(tables, first, mark)`; caché por base en `get_schema`; actualizar los usos de `SchemaDDL`; prueba en `tests/unit/test_db_schema.py` y comprobar que el DDL de las 20 bases de S1 no cambia
- [X] T007 Implementar `Elements` (objeto de valor) y `SqlElementExtractor` (inyecta `DbSchema`; normalización de comillas, calificación con `sqlglot`, `extract(sql) -> Elements` sin lanzar) en `src/schema_agent/state/elements.py` (R1–R2, contracts/estado.md) hasta que pase T004; `ruff` y `mypy --strict` sin errores
- [X] T008 Implementar `StateItem`, `Trace`, `SchemaState` (`empty()`, `apply(elements, turn, theta) -> (SchemaState, Trace)` sin modificar el receptor, `active_tables`, `to_dict()`), `StateTimeline` y `StateTracker` (inyecta `SqlElementExtractor` y θ; `replay(history)`) en `src/schema_agent/state/state.py` (R3, data-model.md) hasta que pase T005; `state/` no importa de `context/`, `configs/` ni `gate/`; `ruff` y `mypy --strict` sin errores
- [X] T009 Implementar `arnes parser-check --split train` en `src/schema_agent/cli.py` (contracts/cli.md): analiza todas las referencias de *train* con `SqlElementExtractor`, escribe `resultados/compuerta/analizador_train.json` (total, analizadas, porcentaje, fallos con base y SQL) y sale con código ≠ 0 si el porcentaje es < 99 %; ejecutarlo y versionar el resultado (FR-007, **puerta SC-002**)
- [X] T010 [P] Catálogo de configuraciones (FR-020, R10): atributos `label`, `description` y `sprint` en `Configuration` y en P (`src/schema_agent/configs/base.py`, `src/schema_agent/configs/p.py`), lista `PLANNED` (R, A, B1, B2, C) y función `catalogue()` que devuelve las construidas y las previstas; `src/schema_agent/ui/views.py` deja su lista `CONFIGS` y usa `catalogue()`; prueba en `tests/unit/test_catalogue.py`

**Checkpoint**: estado reproducible y analizador ≥ 99 % de las referencias de *train*.

---

## Phase 3: User Story 1 - Construir el estado y comprobar su mecanismo sin modelo (Priority: P1) 🎯 MVP

**Goal**: representación (`StateRenderer`), vistas del esquema (`context/`) y subesquema restringido para cualquier diálogo, y G1(a) medido sin modelo sobre la muestra de ajuste.

**Independent Test**: `arnes gate --g1-only` sobre la muestra de ajuste da G1(a) = 100 % con el SQL de referencia como historial, sin llamadas al modelo; repetir da el mismo resultado.

### Tests for User Story 1

- [X] T011 [P] [US1] Prueba unitaria en `tests/unit/test_render.py` (R4): `StateRenderer.render` produce el bloque con las listas `Tables`, `Columns` (con roles), `Filter values`, `Joins`, orden de menor a mayor edad y alfabético; con `with_memory=False` (B1-min) el mismo texto sin `(from turn k, unused for a turns)` y con `with_memory=True` con ellos, de modo que la diferencia entre ambos sea solo esa anotación (D1); bloque vacío sin elementos
- [X] T012 [P] [US1] Pruebas unitarias en `tests/unit/test_candidates.py` y `tests/unit/test_schema_views.py` (R5): `LexicalCandidates` (minúsculas, palabras vacías, plural simple, división por `_` y mayúsculas internas, 2 puntos por palabra del nombre de tabla y 1 por columna, palabras de ≥ 3 letras, empates por nombre); `FullSchemaView` (DDL de S1); `ActiveFirstSchemaView` (tablas activas primero con `-- active in this conversation`); `RestrictedSchemaView` con un `CandidateSource` doble fijo: estado + vecinas a distancia ≤ d + K candidatas, `TableOrigin` con precedencia `state` > `neighbour` > `candidate` > `fallback`, esquema completo en el turno 1 y con estado vacío, respaldo `full_schema` si el conjunto queda vacío, alternativa `candidate_neighbours`; caso de aceptación 4 de US1
- [X] T013 [P] [US1] Prueba unitaria en `tests/unit/test_groups.py` (R6): grupos disjuntos cuya unión son las 140 bases; reparto 0,15 / 0,55 / 0,30 de los diálogos de ≥ 4 turnos; diálogos sin turnos excluidos; muestreo por rondas (un diálogo por base y ronda, primero ≥ 4 turnos, luego 3); reproducible con la semilla; fallo si la huella de `train.json` no coincide; toda base de la muestra pertenece a su grupo
- [X] T014 [P] [US1] Prueba unitaria en `tests/unit/test_g1.py` (R8) con diálogos sintéticos: G1(a) cuenta los elementos necesarios aparecidos en `SQL_t−j` con j ≤ θ + 1 sin reinicio posterior; cobertura y margen de recuperación con un historial predicho que omite un elemento en `SQL_t−1` que el estado conserva; G1(b) por turno t ≥ 2 con las tablas del SQL de referencia

### Implementation for User Story 1

- [X] T015 [P] [US1] Implementar `StateRenderer` en `src/schema_agent/state/render.py` (R4) hasta que pase T011; `ruff` y `mypy --strict` sin errores
- [X] T016 [P] [US1] Implementar `CandidateSource` (`Protocol`) y `LexicalCandidates` (lista fija de palabras vacías en el código) en `src/schema_agent/context/candidates.py`, y `SchemaView` (`Protocol`), `SchemaContext`, `RestrictedSchema`, `FullSchemaView`, `ActiveFirstSchemaView` y `RestrictedSchemaView` (inyecta `CandidateSource`, d, K y `Fallback`) en `src/schema_agent/context/views.py` (R5, R14) hasta que pase T012; `ruff` y `mypy --strict` sin errores
- [X] T017 [US1] Implementar los grupos y el muestreo por grupo en `src/schema_agent/data/groups.py` y `src/schema_agent/data/sample.py` (`Sample` con `group` y `criteria`), y las órdenes `arnes groups --seed 2026` y `arnes sample --group … --n … --seed 2026` en `src/schema_agent/cli.py` hasta que pase T013 (FR-010)
- [X] T018 [US1] Generar y versionar `resultados/muestras/s2_grupos_s2026.json` y la muestra de ajuste (`--group tuning --n 60`); comprobar que repetir las órdenes da archivos idénticos
- [X] T019 [US1] Implementar `MechanismCheck` en `src/schema_agent/gate/g1.py` (R8; usa `StateTracker` y `RestrictedSchemaView` sin duplicar su lógica) y `arnes gate --g1-only --sample <ruta>` en `src/schema_agent/cli.py` hasta que pase T014; ejecutarlo sobre la muestra de ajuste y versionar `resultados/compuerta/g1_ajuste.json` (G1(a) debe dar 100 %; si no, se corrige el código, no el criterio)

**Checkpoint**: mecanismo comprobado sin modelo; módulos `state/` completos y listos para S4.

---

## Phase 4: User Story 2 - Ajustar las configuraciones en la muestra de ajuste (Priority: P2)

**Goal**: A0, B1-min, B2-min y C-min ejecutables; ajuste de B (≤ 3 iteraciones) y de C (≤ 2), anotado antes de cada ejecución; parámetros congelados.

**Independent Test**: las cuatro configuraciones corren de extremo a extremo con el modelo simulado; cada iteración de ajuste figura en research.md en un commit anterior a su ejecución; `config/estado.toml` final = la mejor versión según su criterio.

### Tests for User Story 2

- [X] T020 [P] [US2] Prueba unitaria en `tests/unit/test_config_a0.py`: el *prompt* de A0 contiene, en orden, todas las líneas de `p.txt` sin cambios más la sección «SQL query predicted for the previous question:» con `SQL_t−1` o `(none)` en el turno 1; una sola llamada; `uses_predicted_sql = True`
- [X] T021 [P] [US2] Prueba unitaria en `tests/unit/test_config_stateful.py`: `CarryOverView` usa solo `SQL_t−1` y `MemoryView` el historial completo con origen y edad; `B1Min`, `B2Min` y `CMin` hacen una sola llamada y solo difieren en sus dos estrategias (vista de elementos, vista del esquema; plan.md, «Diseño del código»); con la misma historia, el *prompt* de B1-min y el de B2-min solo difieren en la memoria (D1); C-min recibe el esquema de `RestrictedSchemaView` (completo en el turno 1); `details` con `prev_parse_status`, `state_block`, `state`, `trace` y `restricted` según la tabla de data-model.md; ninguna configuración recibe el SQL de referencia; un SQL que se analiza pero falla al ejecutarse actualiza el estado (FR-008)
- [X] T022 [P] [US2] Prueba de integración en `tests/integration/test_run_stateful.py`: las cuatro configuraciones de extremo a extremo con el modelo `simulado` sobre 3 diálogos; interrumpir B2-min y C-min a mitad de un diálogo y reanudar da los mismos `details` (estado, traza, subesquema) que una ejecución sin interrupción (FR-021); reanudar con otra huella de `config/estado.toml` o de plantilla se rechaza
- [X] T023 [P] [US2] Prueba unitaria en `tests/unit/test_tuning_criterion.py` para `TuningCriterion`: criterio de B = EX en t ≥ 2 de B2-min; criterio de C = EX en t ≥ 2 de C-min frente a la línea base C0, inválido si G1(b) < 95 %; empate → no se conserva; el registro `resultados/ajuste/iteraciones.json` rechaza una cuarta iteración de B, una tercera de C y una iteración cuya anotación en research.md no está versionada antes de su primera ejecución (FR-013, R15)

### Implementation for User Story 2

- [X] T024 [P] [US2] Crear `src/schema_agent/configs/prompts/a0.txt` (P v2 literal + sección de `SQL_t−1`) y `src/schema_agent/configs/prompts/estado.txt` (`a0.txt` + bloque e instrucción de R4)
- [X] T025 [US2] Implementar A0 en `src/schema_agent/configs/a0.py` (registrada como `A0`, con `label`, `description` y `sprint = "S2"`) hasta que pase T020
- [X] T026 [US2] Implementar en `src/schema_agent/configs/stateful.py` `ElementView` (`Protocol`), `CarryOverView` y `MemoryView`, la clase abstracta `StatefulConfig` (método plantilla `answer()`: vista de elementos → `StateRenderer` → vista del esquema → *prompt* → una llamada → `details`; sin estado interno: `start_dialogue` carga el `DbSchema`) y las subclases `B1Min`, `B2Min` y `CMin`, que solo declaran sus dos estrategias; dependencias (cliente, `StateParams`, colaboradores) inyectadas por constructor y creadas en la fábrica registrada; hasta que pase T021
- [X] T027 [US2] Registrar `params_sha256` y las huellas de plantilla en `run.json` y exigir que coincidan al reanudar, en `src/schema_agent/harness/runner.py` (`new_run`, `resume_mismatches`), hasta que pase T022
- [X] T028 [US2] Comprobar que `arnes estimate` funciona con las cuatro configuraciones (historial aproximado con las referencias, declarado) y añadir el caso a `tests/unit/test_cost.py`
- [X] T029 [US2] Implementar `TuningCriterion` y el registro de iteraciones (R15) en `src/schema_agent/gate/tuning.py` y `arnes tuning-criterion --runs …` en `src/schema_agent/cli.py` hasta que pase T023; `ruff` y `mypy --strict` sin errores
- [X] T030 [P] [US2] Prueba e2e en `tests/e2e/test_catalogue_tabs.py`: las pestañas muestran P, A0, B1-min, B2-min y C-min activas y R, A, B1, B2, C desactivadas, y el formulario de nueva ejecución ofrece las cuatro nuevas (FR-020)
- [X] T031 [US2] Mostrar en la pantalla de diálogo de la interfaz, bajo cada turno, el bloque de estado y las tablas del subesquema de `details` cuando existan (`src/schema_agent/ui/templates/` y `src/schema_agent/ui/views.py`), sin pantallas nuevas; comprobar que las capturas de S1 (P) no cambian

### Tuning (autora: gasto real, muestra de ajuste)

- [X] T032 [US2] **(autora: límite en USD)** Iteración 0: `arnes estimate` y `arnes run` de A0, B1-min, B2-min y C-min sobre la muestra de ajuste con `config/estado.toml` inicial; `arnes tuning-criterion`; anotar los valores de partida en «Registro de ajuste» de research.md
- [X] T033 [US2] **(autora)** Iteración B1: anotar en research.md el cambio (representación, reglas, θ, campos o instrucción) y el resultado esperado y versionar; ejecutar B1-min y B2-min; criterio; conservar o descartar en `config/estado.toml`
- [X] T034 [US2] **(autora, opcional)** Iteración B2 con el mismo procedimiento que T033 — no se ejecuta: B congelada tras B1 (decisión de la autora, 2026-12-01)
- [X] T035 [US2] **(autora, opcional)** Iteración B3 (no se ejecuta; B congelada tras B1) con el mismo procedimiento; congelar B (como máximo 3 iteraciones de B en total) y ejecutar C-min con B congelada sobre la muestra de ajuste: línea base C0 de las iteraciones de C (R15)
- [X] T036 [US2] **(autora)** — no se ejecuta C1: C congelada en C0 (decisión de la autora, 2026-12-01; research.md, «Congelación de C»). Texto original: Iteraciones C1 y, opcionalmente, C2 (profundidad de vecinas, K, respaldo), anotadas antes de ejecutarse; ejecutar C-min; criterio frente a C0 con G1(b) ≥ 95 %; congelar C y `config/estado.toml`

**Checkpoint**: configuraciones congeladas; registro de ajuste completo.

---

## Phase 5: User Story 3 - Registro previo, ejecución de confirmación y decisión de la compuerta (Priority: P3)

**Goal**: n por potencia, muestra de confirmación, registro previo versionado, una ejecución de confirmación y el informe de la compuerta.

**Independent Test**: el historial del repositorio muestra el commit del registro previo antes de las ejecuciones de confirmación; `arnes gate` reproduce el informe desde los registros sin llamar al modelo.

### Tests for User Story 3

- [X] T037 [P] [US3] Prueba unitaria en `tests/unit/test_stats.py` para `PairedBootstrap` y `PowerCalculator` (R7): *bootstrap* pareado por diálogo (las mismas remuestras para las dos configuraciones, 10 000 remuestras, semilla 2026) con datos sintéticos de diferencia conocida, intervalo de percentiles al 95 %, reproducible; diferencias por grupo de turno (2, 3, ≥ 4, uniendo 4 y > 4); IM por diálogo; coste medio por turno; potencia: menor n con 2,80 · SE_aj · √(n_aj / n) ≤ 3 pp, con n ≥ 200 y n ≤ capacidad
- [X] T038 [P] [US3] Prueba unitaria en `tests/unit/test_gate.py` para `GateEvaluator`: veredictos G2 (≥ +3 pp y el intervalo excluye 0), G3 (IM ≥ −1 pp; cada grupo de turno ≥ −3 pp en EX), G4 (coste por turno de C-min ≤ B2-min y ≤ 1,10 × A0), G1 ((a) 100 %, (b) ≥ 95 %) y `gate = failed` con el criterio que falla; procedencia del estado (SC-003, R15): el estado reconstruido desde el SQL predicho registrado coincide con el registrado en `details` y el informe da el porcentaje (100 %); secundarios sin veredicto; error si las ejecuciones difieren en muestra, modelo o registro previo
- [X] T039 [P] [US3] Prueba unitaria en `tests/unit/test_prereg.py`: `arnes run --prereg` rechaza un archivo sin versionar o con cambios sin commit, sin llamar al modelo, y guarda `{path, sha256, commit}` en `run.json`

### Implementation for User Story 3

- [X] T040 [US3] Implementar `PairedBootstrap` y `PowerCalculator` (estadística pura, sin lógica del protocolo) en `src/schema_agent/gate/stats.py` hasta que pase T037, y `arnes power` en `src/schema_agent/cli.py` (contracts/cli.md); `ruff` y `mypy --strict` sin errores
- [X] T041 [US3] Implementar `GateEvaluator` y `GateReport` en `src/schema_agent/gate/report.py` (compone `MechanismCheck` y `PairedBootstrap`) y `arnes gate --runs … [--robustness …]`: escribe `resultados/compuerta/<id>/informe.json` y un resumen en texto, hasta que pase T038; `ruff` y `mypy --strict` sin errores
- [X] T042 [US3] Implementar `--prereg` en `arnes run` (`src/schema_agent/cli.py`, `src/schema_agent/harness/runner.py`) hasta que pase T039
- [X] T043 [US3] Revisión con `/simplify` y `/code-review` de `src/schema_agent/state/`, `context/`, `configs/a0.py`, `configs/stateful.py` y `gate/`, comprobando también el diseño de plan.md («Diseño del código»: inmutabilidad, una responsabilidad por clase, dependencias en un solo sentido, sin cadenas mágicas) y que `ruff check`, `ruff format --check` y `mypy` pasan sin errores; correcciones aprobadas por la autora antes del registro previo (un error en el análisis tras el registro previo invalidaría la compuerta)
- [X] T044 [US3] **(autora)** Elegir el segundo modelo de bajo coste (R12): listar candidatos estables con precio y fuente; anotar la elección en research.md y su precio en `config/precios.toml`; si es de otro proveedor, la tarea T052 añade su cliente
- [X] T045 [US3] `arnes power` con A0 de la iteración 0 y la ejecución de C-min conservada (C0 o la última iteración de C conservada) → n; `arnes sample --group confirmation --n <n> --seed 2026`; versionar la muestra
- [X] T046 [US3] `arnes gate --g1-only` sobre la muestra de confirmación (G1(a) = 100 % antes de gastar)
- [X] T047 [US3] Redactar `specs/003-mvp-estado/preregistro.md` (data-model.md, Preregistration): G1–G4 y umbrales, n con SE_aj y diferencia mínima detectable, semilla y remuestras, huellas de `a0.txt`, `estado.txt` y `config/estado.toml`, versiones, muestra (ruta y huella), segundo modelo
- [X] T048 [US3] **(autora: aprobación)** Commit propio del registro previo con `config/estado.toml`, `configs/prompts/`, `configs/a0.py`, `configs/stateful.py`, `gate/` y la muestra de confirmación; desde aquí nada de eso cambia
- [X] T049 [US3] **(autora: límite en USD)** Confirmación: `arnes estimate` y `arnes run --prereg specs/003-mvp-estado/preregistro.md` de A0, B1-min, B2-min y C-min con el modelo principal (una sola ejecución por configuración; reanudar tras una parada por límite no cuenta como otra)
- [X] T050 [US3] `arnes gate --runs <A0> <B1-min> <B2-min> <C-min>` → informe versionado en `resultados/compuerta/`; presentar a la autora el veredicto criterio por criterio
- [X] T051 [US3] **(autora: decisión; condicional)** Si la compuerta falla: un rediseño anotado en research.md antes de ejecutarse, nuevo registro previo con la muestra de rescate (`--group rescue`, mismo n), confirmación y `arnes gate` (repiten T045–T050 sobre el grupo de rescate); si vuelve a fallar, el estado se reporta como exploratorio o negativo y no hay tercer intento (FR-015). **Resuelta sin rescate** (autora, 2026-12-02): el rescate quedó en reserva (research.md, «Decisión tras la compuerta») y, como la estimación de A-min + estado en 004 (+1,44 pp < +4,0 pp) no activa la regla de rescate, el grupo de rescate no se usa; S2 se reporta como efecto positivo no confirmado

**Checkpoint**: compuerta decidida y documentada.

---

## Phase 6: User Story 4 - Robustez con un segundo modelo y cierre del sprint (Priority: P4)

**Goal**: las cuatro configuraciones congeladas con el segundo modelo y §4.3 de la tesis con cifras generadas.

**Independent Test**: el informe de robustez usa la misma muestra, versiones y *script*; las macros de §4.3 coinciden con `resultados/compuerta/`.

- [X] T052 [US4] **(condicional)** Si el segundo modelo es de otro proveedor: cliente en `src/schema_agent/llm/` con la interfaz común (conteo de *tokens*, coste, reintentos, límite) y prueba con respuestas simuladas en `tests/unit/test_llm_second.py`. **No aplica**: el segundo modelo (`gemini-3.1-flash-lite`) usa el cliente de Gemini existente (research.md, R12)
- [X] T053 [US4] **(autora: límite en USD)** Robustez: `arnes run --prereg …` de las cuatro configuraciones con el segundo modelo sobre la misma muestra de confirmación; `arnes gate --runs … --robustness …`; informe versionado (FR-016, SC-011). **Hecha dentro de T049–T050**: las cuatro ejecuciones con el segundo modelo (1,088794 USD, límite 2,00) y la sección `robustness` del informe de la compuerta
- [X] T054 [P] [US4] Crear `../analysis/src/tesis/cifras_s2.py` (macros de `resultados/compuerta/` y de las muestras: tamaños, G1–G4, secundarios, robustez, coste total del sprint) que escribe `../latex/tesis/cifras_s2.tex`, y la regla `cifras-s2` en `../Makefile`
- [X] T055 [US4] Redactar §4.3 «Validación de concepto del estado del esquema» en `../latex/tesis/capitulos/05-implementacion.tex` (sustituir el `\pendiente`): configuraciones, muestras, protocolo de ajuste, registro previo, resultado de la compuerta y robustez, como validación de concepto en *train* sin afirmaciones de eficacia (FR-019), con todas las cifras por macros de `cifras_s2.tex` (FR-023, SC-012); citas solo de `../bib/` verificadas

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T056 [P] Actualizar `README.md` de `artefacto/` (órdenes nuevas, configuraciones de S2, cómo reproducir la compuerta)
- [X] T057 [P] Ejecutar los escenarios 1 y 2 de `quickstart.md` y anotar el resultado en `specs/003-mvp-estado/quickstart.md`
- [X] T058 [P] Estado de FR-001–FR-023 y SC-001–SC-012 con su evidencia (pruebas, ejecuciones, informe) en `specs/003-mvp-estado/checklists/requirements.md`
- [X] T059 Marcar como resueltos en `specs/002-mvp-arnes/tasks.md` los dos aplazados de S2 (catálogo de configuraciones, reconstrucción del estado al reanudar), con las tareas que los cierran (T010, T022, T026)
- [X] T060 Cerrar el sprint S2: `../PLAN_FASES.md` (estado, decisiones, coste real; en el Hito 2 el *handoff* de cada sprint es `specs/<feature>/`), `../README.md` y `../latex/tesis/` (`make cifras-s2`, `make tesis`) en el commit de cierre

---

## Dependencies & Execution Order

### Phase dependencies

- **Setup (fase 1)**: sin dependencias; T002 y T003 en paralelo tras T001.
- **Foundational (fase 2)**: depende de Setup; bloquea todas las historias. **T009 (SC-002) debe pasar antes de seguir.**
- **US1 (fase 3)**: depende de la fase 2.
- **US2 (fase 4)**: depende de US1 (usa `render`, `restrict` y la muestra de ajuste). El ajuste (T032–T036) depende de
  T020–T031 y es secuencial.
- **US3 (fase 5)**: T037–T042 pueden empezar tras la fase 2; T043 tras T042 y T029; T044 en cualquier momento antes de
  T047; T045–T050 dependen del ajuste congelado (T036) y de T043; T051 solo si la compuerta falla.
- **US4 (fase 6)**: T053 depende de T048, T044 y, si procede, T052; T054–T055 dependen de T050 y T053.
- **Polish (fase 7)**: T056–T059 tras US3; T060 cierra el sprint.

### Within each user story

- Las pruebas se escriben primero y deben fallar antes de implementar.
- Objetos de valor y clases de `state/` y `context/` → configuraciones → órdenes de la CLI → ejecuciones de la autora.
- Cada tarea de código termina con `uv run ruff check`, `uv run ruff format --check` y `uv run mypy` sin errores (R14).
- Las iteraciones de ajuste y el registro previo se versionan antes de su ejecución (SC-004).

### Parallel opportunities

- Setup: T002, T003.
- Foundational: T004, T005 y T010 en paralelo; T006 → T007 → T008 → T009.
- US1: T011–T014 en paralelo; T015 y T016 en paralelo; luego T017 → T018 → T019.
- US2: T020–T024 y T030 en paralelo; T025 → T026 → T027; T028, T029 y T031 tras T026.
- US3: T037–T039 en paralelo y en paralelo con US2; T040–T042 tras sus pruebas.
- US4: T054 en paralelo con T052.
- Polish: T056–T058.

## Parallel Example: User Story 1

```text
T011 tests/unit/test_render.py
T012 tests/unit/test_candidates.py y test_schema_views.py
T013 tests/unit/test_groups.py
T014 tests/unit/test_g1.py
```

## Parallel Example: User Story 2

```text
T020 tests/unit/test_config_a0.py
T021 tests/unit/test_config_stateful.py
T022 tests/integration/test_run_stateful.py
T023 tests/unit/test_tuning_criterion.py
T024 src/schema_agent/configs/prompts/a0.txt y estado.txt
```

## Implementation Strategy

### MVP first (US1)

1. Fases 1 y 2, con el analizador (T009, SC-002) como primera puerta.
2. Fase 3 (US1): estado, representación, restricción, grupos y G1(a) sin modelo.
3. **Parar y validar**: G1(a) = 100 % en la muestra de ajuste, sin gasto.

### Incremental delivery

1. US2: configuraciones con el modelo simulado; después el ajuste con gasto real (límite de la autora en cada
   ejecución).
2. US3: análisis y revisión de código antes del registro previo; registro previo; una confirmación; compuerta.
3. US4: robustez y §4.3.
4. Fase 7: documentación, comprobaciones y cierre (T060).

### Notes

- Ninguna tarea llama al proveedor real salvo T032–T036, T049, T053 y, si procede, T051.
- Ninguna cifra se escribe a mano: todo sale de `resultados/` o de la salida de las órdenes.
