---
description: "Lista de tareas de la feature 007-valores-ejemplos"
---

# Tasks: Ejemplos en la entrada y búsqueda de valores

**Input**: documentos de diseño de `specs/007-valores-ejemplos/`:
- plan.md (commit `48da8b2`), spec.md (`a7d448a`; Q1 A, Q2 A) y research.md (R1–R11);
- data-model.md, contracts/ (modulo, cli) y quickstart.md.

**Prerequisites**:
- plan.md y spec.md (obligatorios);
- A0 (003); A-min (004); A-min-estado-col y su respaldo (005);
- de 006: `inherit/section.py` (`ANCHOR`), `inherit/report.py` (`validate_pair`, `public_data`, métricas, potencia);
- `gate/stats.py` (`PairedBootstrap`, `PowerCalculator`) y `posthoc/embeddings.py` (`CachedEmbedder`, `gemini_call`);
- la raíz `sparc_ampliado/n100` y `cosql_ampliado/n100` (005, R21);
- `s2_tuning_s2026_n225.json`;
- las ejecuciones de ajuste sin componente `20261202-175141_A-min_train_s2026` y
  `20261203-234615_A-min-estado-col_train_s2026` (R7).

**Tests**: incluidos (TDD, petición de la autora).
- `pytest` unitario y de integración con el modelo `simulado` o un cliente guionizado, sin llamadas al proveedor.
- Los vectores de las pruebas vienen de un *embedder* fijo inyectado (`FixedEmbedder` en `tests/unit/_embedders.py`);
  la fuente de candidatas de Ag+E2, de `FixedSource`, como en 006. Ninguna prueba crea `CachedEmbedder` con
  `gemini_call`.
- Cada tarea de prueba se escribe primero y debe fallar antes de su tarea de implementación.
- Las bases de juguete se crean en `tmp_path` con `sqlite3`, como en 004–006.

**Organización**: por historia de usuario, en el orden de prioridad de spec.md (US1 → US4). Las rutas son relativas a
`artefacto/`, salvo las que empiezan por `../`.

**Commits** (constitución 3.1.0, decisión de la autora del 2026-12-02):
- uno por fase o historia de usuario cerrada, pruebas e implementación juntas y en verde, con sus tareas marcadas `[X]`
  en este archivo;
- uno por lote de ejecuciones con gasto y sus resúmenes;
- el registro previo (T040) en un commit propio **antes** de la primera ejecución de la compuerta;
- el cierre del sprint (T051);
- una etiqueta anotada en el último commit de cada unidad (`s4c/us1`, `s4c/ajuste`, `s4c/preregistro`,
  `s4c/compuerta`, `s4c/cierre`) y su fila en `../historial/HITOS_GIT.md` en el commit de la unidad siguiente.

**Tareas que requieren a la autora**:
- límites en USD y gasto real: T027 (vectores), T030 (ajuste) y T042 (compuerta);
- decisión de R9 si el ajuste no muestra efecto: T033;
- aprobación del registro previo: T040.

El resto se ejecuta sin clave ni gasto.

**Calidad en cada tarea de código**: sin errores en `uv run ruff check`, `uv run ruff format --check` y `uv run mypy`
(estricto también en `fewshot/`), y `uv run pytest` en verde.

**Invariantes de todas las tareas**:
- No cambian:
  - `src/schema_agent/configs/{a0,p,stateful}.py`, `src/schema_agent/configs/prompts/`;
  - `src/schema_agent/agentic/` (incluidos `prompts/` y `expanded.py`);
  - `src/schema_agent/inherit/` (solo se importa);
  - `config/*.toml` y las muestras existentes.
- La copia de SParC y las raíces ampliadas no se modifican; la búsqueda de valores abre las bases en solo lectura.
- Ninguna tarea usa SParC *dev*; el banco sale solo de SParC *train*.
- De CoSQL solo se versionan agregados.
- Ninguna cifra se escribe a mano.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes).
- **[Story]**: historia de usuario a la que pertenece la tarea (US1–US4).

---

## Phase 1: Setup

**Purpose**: paquete y registro vacíos.

- [X] T001 Crear el paquete `src/schema_agent/fewshot/` (`__init__.py` con el *docstring* del paquete y la referencia a `specs/007-valores-ejemplos/`) y el directorio `src/schema_agent/fewshot/prompts/`; añadir `fewshot` a la lista estricta de `mypy` en `pyproject.toml`
- [X] T002 Añadir `import schema_agent.fewshot.configs` a `_load_builtin()` en `src/schema_agent/configs/base.py`, con su comentario (`# 007: registra A-min-ej{1,2,3}[v] y A-min-estado-col-ej{1,2,3}[v]`), y crear `src/schema_agent/fewshot/configs.py` vacío para que la importación funcione

---

## Phase 2: Foundational (bloquea US1–US3)

**Purpose**: los tipos del modelo de datos y el *embedder* fijo de las pruebas.

- [X] T003 [P] Prueba de tipos en `tests/unit/test_fewshot_types.py`:
  - `FewshotVariant` ∈ {`V1`, `V2`, `V3`} con k = 3, 6, 3 y texto de consulta «pregunta» (V1, V2) o «pregunta
    anterior | pregunta» (V3);
  - `BankItem`: «`prev_question` y `prev_sql` obligatorios si `turn ≥ 2`» y nulos si `turn = 1` (`ValueError` si no);
  - `Retrieval`: `group` ∈ {`first`, `followup`}; «longitud de `items` ≤ k»; `short` verdadero si hay menos de k;
  - `ValueFix`: `stage` ∈ {`generation`, `correction`}; `status` ∈ {`exact`, `replaced`, `ambiguous`,
    `no_match`, `no_table`, `unparseable`}; `value` no nulo si y solo si `status = replaced`;
  - `to_dict()` de cada tipo con las claves de data-model.md.
- [X] T004 Implementar los tipos de T003 en `src/schema_agent/fewshot/types.py` (`StrEnum` y `dataclass(frozen=True, slots=True)`, como `inherit/types.py`) y `FixedEmbedder` en `tests/unit/_embedders.py` (vectores deterministas por texto, sin red, con recuento de textos pedidos)

**Checkpoint**: tipos en verde; las historias pueden empezar.

---

## Phase 3: User Story 1 - Banco, componentes y prueba sin gasto (Priority: P1) 🎯 MVP

**Goal**: banco, recuperación, bloque, búsqueda de valores y las doce configuraciones, ejecutables con el modelo
simulado y un *embedder* fijo (FR-001–FR-009, SC-001, SC-002).

**Independent Test**:
- la prueba de integración de T011 en los dos brazos, con y sin búsqueda de valores;
- en `turns.jsonl`, cada turno tiene `details.fewshot` con ejemplos de otras bases y fuera de la muestra de ajuste, y en
  t ≥ 2 cada ejemplo trae su turno anterior;
- A-min y A-min-estado-col sin cambios de huellas.

### Tests for User Story 1 ⚠️ (escribir primero; deben fallar)

- [X] T005 [P] [US1] Prueba del banco (R1) en `tests/unit/test_fewshot_bank.py`, con un SParC de juguete en `tmp_path`:
  - excluye los índices de las muestras dadas; dos grupos (primeros turnos y seguimientos);
  - cada seguimiento lleva la pregunta y el SQL de referencia del turno anterior de su diálogo;
  - `sha256` estable y distinto si cambia la exclusión;
  - prueba de datos (`skipif` sin SParC): con `s2_tuning_s2026_n225.json`, 2809 diálogos tras la exclusión (2805 con turnos: 38, 70, 71 y 427 no tienen), 8245 ejemplos y 130 bases (corrección del revisor, 2026-12-09);
    ningún diálogo de la muestra; nunca se lee *dev*.
- [X] T006 [P] [US1] Prueba de la recuperación (R2) en `tests/unit/test_fewshot_retrieval.py`, con `FixedEmbedder`:
  - turno 1 → grupo `first`; t ≥ 2 → `followup`;
  - ningún ejemplo de la base del turno; orden por coseno descendente y desempate por (diálogo, turno);
  - k = 3 (V1, V3) y 6 (V2); menos candidatos que k → los que haya y `short = true`;
  - V3 consulta con «pregunta anterior | pregunta» en t ≥ 2 y con la pregunta en t = 1;
  - la recuperación no usa el SQL de referencia del turno ni el SQL predicho;
  - `texts()` devuelve los textos del banco de la variante para `fewshot-bank`.
- [X] T007 [P] [US1] Prueba del bloque (R3) en `tests/unit/test_fewshot_block.py`:
  - encabezado `Examples from other databases:` y, por ejemplo, `Previous question:`/`Previous SQL:` (solo en
    seguimientos), `Question:` y `SQL:`;
  - orden creciente de parecido (el más parecido, el último);
  - inserción justo antes de `Current question: ` en los *prompts* reales de A0 y de C-min; sin el anclaje o con dos →
    `ValueError`; sin ejemplos → *prompt* sin cambios.
- [X] T008 [P] [US1] Prueba de la búsqueda de valores (R4) en `tests/unit/test_fewshot_values.py`, con una base de juguete:
  - `name = 'alice'` con valor real `Alice` → `replaced`; `'Alice'` → `exact`; `' Alice '` → `replaced`;
  - `IN ('alice', 'BOB')` → cada literal por separado; `!=` y `<>` también;
  - alias (`T1.name`), columna sin calificar con una sola tabla en el ámbito, y con dos tablas que la tienen →
    `no_table`;
  - dos valores reales distintos solo en mayúsculas → `ambiguous`, sin cambio; ninguno → `no_match`;
  - cadenas entre comillas dobles (estilo de Spider) se leen como literales;
  - LIKE, números y fechas sin tocar; SQL no analizable → `unparseable` y SQL igual;
  - la base se abre en solo lectura y `fix` nunca lanza excepciones.
- [X] T009 [P] [US1] Prueba del envoltorio (R5, FR-009) en `tests/unit/test_fewshot_wrapper.py`, con `FakeClient` o un cliente guionizado:
  - una sola llamada de generación por turno (los ejemplos no añaden llamadas);
  - `details.fewshot` = {`variant`, `k`, `bank_sha256`, `retrieval`, `value_fixes`, `latency_ms`};
  - con `fixer`, el SQL devuelto es el corregido y `value_fixes` lleva `stage = generation`; sin `fixer`, lista vacía;
  - la recuperación se guarda por turno: el respaldo y la estimación no la repiten;
  - `start_dialogue` vacía la caché.
- [X] T010 [P] [US1] Prueba de las configuraciones (contracts/modulo.md, SC-002) en `tests/unit/test_fewshot_configs.py`:
  - las doce se registran con `sprint = "S4c"`; `A-min-ej{k}[v]` envuelve A0 y `A-min-estado-col-ej{k}[v]` envuelve
    `_CMinWith`, con `full` = `A-min-ej{k}[v]` y la misma recuperación;
  - `params_sha256` igual al de la configuración congelada; `prompt_sha256` = SHA-256 de la huella congelada más
    las de `ejemplos.txt` y del banco;
  - regresión: A-min y A-min-estado-col tienen el mismo `prompt_sha256` y el mismo *prompt* de un turno de juguete
    antes y después de importar `schema_agent.fewshot`;
  - con `v`, un SQL corregido por el flujo agéntico pasa también por la búsqueda (`stage = correction`), en Ag y en
    Ag+E2, tanto en el primer intento como en el respaldo;
  - el *embedder* de ejecución solo lee la caché: un texto sin vector lanza un error que pide `fewshot-bank`, sin
    llamar a la API.
- [X] T011 [P] [US1] Prueba de integración en `tests/integration/test_fewshot_configs.py`, con una base de juguete en `tmp_path`, el modelo `simulado`, `FixedEmbedder` y `FixedSource`:
  - el ejecutor del arnés completa `A-min-ej1`, `A-min-ej2v`, `A-min-estado-col-ej1` y `A-min-estado-col-ej3v`;
  - `turns.jsonl` cumple SC-001;
  - `arnes estimate` da una cota no menor que la de la configuración sin componente.

### Implementation for User Story 1

- [X] T012 [P] [US1] Implementar `ExampleBank` en `src/schema_agent/fewshot/bank.py` (R1). Hace pasar T005.
- [X] T013 [P] [US1] Implementar `ExampleRetriever` en `src/schema_agent/fewshot/retrieval.py` (R2): vectores con la tarea `SEMANTIC_SIMILARITY`, matriz del banco en memoria por grupo, exclusión de la base al recuperar. Hace pasar T006.
- [X] T014 [P] [US1] Escribir `src/schema_agent/fewshot/prompts/ejemplos.txt` (inglés, como los *prompts* congelados) e implementar `render_block` e `insert_block` en `src/schema_agent/fewshot/block.py`, con `ANCHOR` importado de `inherit/section.py`. Hace pasar T007.
- [X] T015 [P] [US1] Implementar `ValueFixer` en `src/schema_agent/fewshot/values.py` (R4): `sqlglot` (dialecto `sqlite`), `sqlite3` en modo `ro` por URI y el límite de tiempo de `harness/sql_exec.py`. Hace pasar T008.
- [X] T016 [US1] Implementar `FewshotWrapper` en `src/schema_agent/fewshot/wrapper.py` (R5): *prompt* y detalles de `inner` por `_prepare` (C-min) o `build_prompt` (A0), como `InheritWrapper`; búsqueda de valores tras la generación. Hace pasar T009.
- [X] T017 [US1] Implementar y registrar las doce configuraciones en `src/schema_agent/fewshot/configs.py` (R6): `A-min-ej{k}[v]` = `AgenticConfig(FewshotWrapper(ConfigA0))` con la búsqueda sobre el SQL corregido; `A-min-estado-col-ej{k}[v]` = subclase de `AMinStateKeepColumns` con `full = A-min-ej{k}[v]`. El *embedder* por defecto lee solo la caché `runs/cache/ejemplos.jsonl` (error ante un texto sin vector; R2), sustituible por inyección; la búsqueda sobre el SQL corregido se aplica en el primer intento y en el respaldo de Ag+E2. Hace pasar T010.
- [X] T018 [US1] Implementar `arnes fewshot-bank` en `src/schema_agent/cli.py` (contracts/cli.md): construye el banco, cuenta los textos sin vector y la cota de gasto, pide confirmación sin `--yes` y se detiene en el límite. Prueba en `tests/unit/test_cli_fewshot.py` con `FixedEmbedder` inyectado (sin red; un banco ya en caché no llama).
- [X] T019 [US1] Ejecutar T011 y `uv run pytest` completo (regresión de 003–006); corregir hasta verde.
- [X] T020 [US1] Commit de US1 (`S4c US1 (T001–T020): paquete fewshot/ y doce configuraciones con prueba simulada`) con las tareas marcadas, `../PLAN_FASES.md` (paso «implementación US1» ✅ y fila del registro) y la etiqueta `s4c/us1`

**Checkpoint**: componentes y configuraciones funcionan sin red y no cambian A-min ni A-min-estado-col.

---

## Phase 4: User Story 2 - Ajuste (Priority: P2)

**Goal**: elegir la variante, decidir la búsqueda de valores y fijar el tamaño de la compuerta, o cerrar (FR-008,
FR-010–FR-014, SC-003).

**Independent Test**: `arnes fewshot-report` sobre las ejecuciones del ajuste da, por variante, EX t ≥ 2, ΔEX con IC,
errores de selección y de valores, literales sustituidos, *tokens*, llamadas, latencia y coste por turno, la variante
elegida y la decisión sobre la búsqueda de valores.

### Tests for User Story 2 ⚠️

- [X] T021 [P] [US2] Prueba de las reglas de error (R8) en `tests/unit/test_fewshot_errors.py`:
  - casos de juguete de `seleccion` (mismas tablas, otro SELECT) y de valores (misma estructura, otros literales;
    comillas dobles como literales);
  - `con_subesquema` verdadero en Ag+E2 y falso en Ag;
  - prueba de datos (`skipif` sin los registros de R21 en `runs/`): reproduce `n.seleccion` y `n.valores` de
    `resultados/exploracion/diseno/diseno.json` (`cotas_ag_e2_r21`).
- [X] T022 [P] [US2] Prueba del informe en `tests/unit/test_fewshot_report.py`, con registros sintéticos (`tests/unit/_records.py`):
  - **Emparejamiento:** por `(diálogo, turno)`; error si difieren la muestra, el modelo o la huella de `tables.json`; pares
    válidos: sin componente → `-ej{k}[v]` del mismo brazo, o `-ej{k}` → `-ej{k}v`.
  - **Medidas por configuración** (FR-011): EX t ≥ 2, QM, IM, EX por posición del turno (1, 2, 3, 4, ≥ 5), *tokens*,
    llamadas, latencia y coste por turno, proporción de turnos t ≥ 2 con EX = 0 y error de selección o de valores,
    literales sustituidos y recuperaciones cortas.
  - **Por par y conjuntas:** ΔEX con IC (`PairedBootstrap`, 10 000 remuestras, semilla 2026); razón de *tokens* Ag+E2/Ag
    (FR-012); variante elegida (FR-008, con un caso de empate dentro de 1 pp); búsqueda de valores `entra` si su ΔEX
    ≥ 0 (Q1), con el caso borde 0.
  - Sin rutas locales en la salida (`public_data`); el mismo informe dos veces (FR-019).
- [X] T023 [P] [US2] Prueba de la potencia en `tests/unit/test_fewshot_report.py`: reutiliza la regla de 006 (margen 2 pp, factor 2,80, mínimo 200, capacidad 1018; ΔEX ≤ 0 → `recomendacion = "decision_autora"`)
- [X] T024 [P] [US2] Prueba de la CLI en `tests/unit/test_cli_fewshot.py`: `fewshot-report` y `fewshot-power` con ejecuciones sintéticas en `tmp_path` escriben `informe.{json,md}` y `potencia.json`, sin modelo; errores de emparejamiento con código ≠ 0

### Implementation for User Story 2

- [X] T025 [US2] Implementar `selection_error` y `value_error` en `src/schema_agent/fewshot/errors.py`: copian `clasificar` (y lo que use) de `resultados/exploracion/fallos/fallos.py` y `enmascarar` de `resultados/exploracion/diseno/diseno.py`, sin cambios de regla; el *docstring* cita ambos orígenes. Hace pasar T021.
- [X] T026 [US2] Implementar `FewshotTuningReport` y `FewshotPower` en `src/schema_agent/fewshot/report.py` (reutilizando `validate_pair`, `public_data`, las métricas y la potencia de `inherit/report.py`) y las órdenes `fewshot-report` y `fewshot-power` en `src/schema_agent/cli.py`. Hace pasar T022–T024.
- [X] T027 [US2] **(autora: límite en USD)** `uv run arnes fewshot-bank --sample resultados/muestras/s2_tuning_s2026_n225.json`: presentar la cota (< 0,1 USD prevista), pedir el límite y ejecutar. Después, ejecución simulada por la CLI de `A-min-ej1v` con `s2_tuning_s2026_n3.json --level n100` (sin llamadas: vectores en caché) y revisión de su `turns.jsonl` con la autora.
- [X] T028 [US2] Commit del código de US2 (`S4c US2 código (T021–T028): reglas de error, informe de ajuste y vectores del banco`) con las tareas marcadas y `../PLAN_FASES.md`; fila de `s4c/us1` en `../historial/HITOS_GIT.md`
- [X] T029 [US2] `uv run arnes estimate` de `A-min-estado-col-ej1`, `-ej2` y `-ej3` en `s2_tuning_s2026_n225.json` con `--level n100`; presentar las estimaciones y el plan de R9
- [X] T030 [US2] **(autora: límites en USD)** Ajuste con gasto (R9):
  1. ejecutar `A-min-estado-col-ej1`, `-ej2` y `-ej3` y aplicar `fewshot-report` con los pares contra
     `20261203-234615_A-min-estado-col_train_s2026`;
  2. si la elegida mejora Ag+E2: estimar y ejecutar `A-min-estado-col-ej{k}v` (par `-ej{k}` → `-ej{k}v`) y después
     `A-min-ej{k}[v]` según la decisión sobre la búsqueda de valores (par contra `20261202-175141_A-min_train_s2026`);
  3. si no: pasar a T033 sin más ejecuciones.
  - Reanudar con el mismo `--run-id` ante cortes de red o un límite agotado; anotar el gasto real.
- [X] T031 [US2] Generar `resultados/ejemplos/ajuste/informe.{json,md}` con todos los pares y `resultados/ejemplos/ajuste/potencia.json` con `fewshot-power` (capacidad 1018). El informe declara que las líneas base son ejecuciones anteriores (R7) y que el ajuste es exploratorio.
- [X] T032 [US2] Presentar a la autora: la variante elegida, la ΔEX con IC de los dos brazos, los errores de selección y de valores, la decisión sobre la búsqueda de valores, el coste por turno y el n recomendado
- [X] T033 [US2] **(autora, solo si la ΔEX de Ag+E2 es ≤ 0 en todas las variantes; R9 y R8 de 006)** Registrar la decisión en `resultados/ejemplos/ajuste/decision.md`: compuerta con n = 1018, o cierre de la iteración como negativa (en ese caso se salta a US4 con la ruta negativa); la ejecución con búsqueda de valores es opcional en esta ruta
- [X] T034 [US2] Commit del lote (`S4c US2 (T029–T034): ajuste de V1–V3 y de la búsqueda de valores`) con los resúmenes, los informes, `decision.md` si existe, las tareas marcadas, `../PLAN_FASES.md` (gasto real) y la etiqueta `s4c/ajuste`

**Checkpoint**: variante, búsqueda de valores y n fijados con datos de ajuste, o iteración cerrada.

---

## Phase 5: User Story 3 - Registro previo y compuerta (Priority: P3) — condicional

**Goal**: veredicto de los ejemplos con criterios fijados antes de ejecutar (FR-015–FR-017, SC-004, SC-005, SC-006).
Solo se ejecuta si T032/T033 lleva a la compuerta.

**No ejecutada (2026-12-09):** el ajuste fue negativo y la autora cerró la iteración sin compuerta
(`resultados/ejemplos/ajuste/decision.md`). T035–T045 no se hacen.

**Independent Test**:
- el commit de `preregistro.md` precede al `started_at` de las cuatro ejecuciones;
- `arnes fewshot-gate` nombra cada criterio con su resultado.

### Tests for User Story 3 ⚠️

- [ ] T035 [P] [US3] Prueba de la muestra en `tests/unit/test_fewshot_sample.py`, con elegibles sintéticos y un orden conocido:
  - la función de orden de `resultados/exploracion/s4c/muestra.py` reproduce los 900 primeros de R21 (prueba de datos
    `skipif` sin la raíz de CoSQL); toma los N siguientes;
  - error si N > capacidad o si hay intersección con `r21_cosql_s2026_n900.json`.
- [ ] T036 [P] [US3] Prueba de la compuerta en `tests/unit/test_fewshot_gate.py`:
  - criterios de FR-017 en los bordes: límite inferior de la ΔEX = 0 → no se cumple; > 0 → se cumple; proporción de
    turnos t ≥ 2 con EX = 0 y error de selección igual → no se cumple; menor → se cumple; `supera` solo con los dos;
  - el informe incluye la EX por posición del turno y la latencia por turno de las cuatro configuraciones; Ag sin
    criterio;
  - rechazos: sin `prereg.sha256` igual al del registro, con otra muestra, modelo o raíz, o con otra configuración;
  - el mismo informe dos veces.
- [ ] T037 [P] [US3] Prueba de la CLI `fewshot-gate` en `tests/unit/test_cli_fewshot.py` (código ≠ 0 ante un rechazo; sin modelo)

### Implementation for User Story 3

- [ ] T038 [US3] Escribir `resultados/exploracion/s4c/muestra.py` (reutiliza el orden de `resultados/exploracion/r21/muestra.py`; toma los N de `potencia.json` tras los 900 primeros; escribe `resultados/muestras/s4c_cosql_s2026_n<N>.json`). Hace pasar T035. Ejecutar `uv run arnes check-gold` sobre la muestra con `--data-root datos_externos/cosql_ampliado/n100`.
- [ ] T039 [US3] Implementar `FewshotGateReport` en `src/schema_agent/fewshot/report.py` y `fewshot-gate` en `src/schema_agent/cli.py` (registro previo con `harness.runner.check_prereg`, como R21). Hace pasar T036 y T037. No cambia nada de lo congelado por el registro previo.
- [ ] T040 [US3] **(autora: aprobación)** Redactar `specs/007-valores-ejemplos/preregistro.md`: el componente de la compuerta (los ejemplos de la variante elegida y, si entró, la búsqueda de valores; FR-017) y sus huellas, el banco (`bank_sha256`), la muestra (SHA-256), la raíz, los criterios de FR-017 y la diferencia mínima detectable, los archivos congelados, y las estimaciones y límites de las cuatro configuraciones. Antes, `fewshot-bank` con la muestra de la compuerta (con límite de la autora). Commit propio `S4c US3 (T035–T040): registro previo de la compuerta de los ejemplos` con la etiqueta `s4c/preregistro`, **antes** de cualquier ejecución; fila de `s4c/ajuste` en `../historial/HITOS_GIT.md`.
- [ ] T041 [US3] Tras el commit del registro previo, ejecutar las pruebas de T036 y T037 y `uv run arnes estimate` de las cuatro configuraciones sobre la muestra de la compuerta, para confirmar huellas y cotas antes de gastar
- [ ] T042 [US3] **(autora: límites en USD)** Ejecutar con `--prereg specs/007-valores-ejemplos/preregistro.md` y `--data-root datos_externos/cosql_ampliado/n100`, en este orden: `A-min`, `A-min-ej{k}[v]`, `A-min-estado-col` y `A-min-estado-col-ej{k}[v]`. Reanudar con el mismo `--run-id` si se agota un límite; anotar el gasto real.
- [ ] T043 [US3] Generar `resultados/ejemplos/compuerta/informe.{json,md}` con `fewshot-gate` y comprobar que lo versionado de CoSQL son solo agregados (SC-006): sin preguntas ni SQL
- [ ] T044 [US3] Presentar el veredicto a la autora tal cual, sin segunda ronda (FR-017)
- [ ] T045 [US3] Commit del lote (`S4c US3 (T041–T045): compuerta de los ejemplos en CoSQL sin R21`) con el informe, `../PLAN_FASES.md` (gasto y veredicto) y la etiqueta `s4c/compuerta`; fila de `s4c/preregistro` en `../historial/HITOS_GIT.md`

**Checkpoint**: veredicto con registro previo.

---

## Phase 6: User Story 4 - Cierre del sprint y documentos vivos (Priority: P4)

**Goal**: iteración 5 en la tesis con cifras generadas y documentos vivos al día (SC-007).

**Independent Test**: `make cifras-s4c && make tesis` sin referencias indefinidas.

- [X] T046 [P] [US4] Escribir `../analysis/src/tesis/cifras_s4c.py`: lee `resultados/ejemplos/{ajuste,compuerta}/informe.json` (o solo el de ajuste en la ruta negativa de T033) y escribe `../latex/tesis/cifras_s4c.tex` con macros `\sCuatroC…` (con `\xspace`, sin dígitos en los nombres). Añadir el objetivo `cifras-s4c` a `../Makefile` y `\input{cifras_s4c}` a `../latex/tesis/main.tex`.
- [X] T047 [US4] Redactar la iteración 5 en `../latex/tesis/capitulos/05-implementacion.tex` (§4.3, tras la iteración 4; estilo impersonal; solo macros):
  - nombres de tesis de las configuraciones con ejemplos (macro nueva en `../latex/tesis/nombres.tex` y fila en el
    anexo de nombres `../latex/tesis/capitulos/07-anexos.tex`), también en la tabla de `sec:mvp-niveles`;
  - qué se probó: banco, recuperación, variantes y búsqueda de valores;
  - el ajuste; el registro previo y la compuerta, si la hubo; el veredicto y su consecuencia para Ag\* y Ag\*+E (S5);
  - limitaciones: posible contaminación de SParC y CoSQL en el modelo; bases compartidas entre SParC y CoSQL.
  - Actualizar `tab:mvp-diseno`, `tab:mvp-sintesis` y `tab:distancia-agente` si cambian, y la fila de «Enriquecimiento
    del esquema y del contenido» en `../latex/tesis/capitulos/04-estado-del-arte.tex` si procede.
- [X] T048 [US4] Actualizar `../README.md` (estado: S4c cerrado, órdenes `fewshot-*`, `make cifras-s4c`) y `../PLAN_FASES.md` (S4c ✅, siguiente: S5)
- [X] T049 [US4] `make cifras-s4c && make tesis`, comprobando el código de salida y que el registro no tiene referencias indefinidas ni cifras escritas a mano en el texto nuevo

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T050 [P] Repasar `quickstart.md` contra las órdenes reales (nombres, opciones, rutas) y marcar como no ejecutado lo que no se ejecute
- [X] T051 Commit de cierre (`S4c cierre (T046–T051): iteración 5 en la tesis y documentos vivos`) con la etiqueta `s4c/cierre`; fila de la última etiqueta pendiente en `../historial/HITOS_GIT.md`

---

## Dependencies & Execution Order

- **Setup (T001–T002) → Foundational (T003–T004) → US1 → US2 → US3 (condicional) → US4 → Polish.** El commit de US1
  (T020) incluye Setup y Foundational.
- US2 necesita las configuraciones de US1, y US3 la configuración elegida y el n de US2. El registro previo depende del
  ajuste.
- Dentro de cada historia: pruebas (fallan) → implementación → ejecución → commit.
- T027 (vectores del banco, gasto mínimo) va antes de cualquier ejecución por la CLI, también la simulada.
- T033 solo se ejecuta si el ajuste no muestra efecto; su ruta negativa salta US3 y va a US4.
- T040 (commit del registro previo) va **antes** de T042; T039 puede hacerse antes o después, siempre que no cambie lo
  que el registro congela.

## Parallel Opportunities

- **US1:** pruebas T005–T011 en paralelo; después T012–T015 en paralelo; T016 → T017 → T018 en serie.
- **US2:** pruebas T021–T024 en paralelo; T025 y T026 en serie con sus pruebas.
- **US3:** pruebas T035–T037 en paralelo.
- **US4:** T046 en paralelo con la redacción de T047.

## Implementation Strategy

1. **MVP = US1:** componentes y configuraciones probados sin red ni gasto. Se detiene para que la autora revise.
2. **US2:** vectores (< 0,1 USD) y ajuste (≈ 2,5 USD; R10), con límites de la autora. Se presenta la variante, la
   decisión sobre la búsqueda de valores y el n antes del registro previo, o la decisión de cierre.
3. **US3 (si procede):** registro previo aprobado y en un commit; después la compuerta (≈ 13 USD con n = 1018). El
   veredicto se informa tal cual.
4. **US4:** tesis y documentos vivos; cierre.
