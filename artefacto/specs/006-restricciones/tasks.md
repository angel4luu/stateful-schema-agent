---
description: "Lista de tareas de la feature 006-restricciones"
---

# Tasks: Restricciones heredadas (módulo de decisión por restricción y edición del SQL previo)

**Input**: documentos de diseño de `specs/006-restricciones/`:
- plan.md (commit `d596509`), spec.md y research.md (R1–R10);
- data-model.md, contracts/ (modulo, cli) y quickstart.md.

**Prerequisites**:
- plan.md y spec.md (obligatorios);
- A0 (003); A-min (004); A-min-estado-col y su respaldo (005);
- `state/elements.py` (`SqlElementExtractor`) y `gate/stats.py` (`PairedBootstrap`, potencia);
- la raíz `sparc_ampliado/n100` y `cosql_ampliado/n100` (005, R21);
- `s2_tuning_s2026_n225.json`;
- las ejecuciones de ajuste sin módulo `20261202-175141_A-min_train_s2026` y
  `20261203-234615_A-min-estado-col_train_s2026` (R7).

**Tests**: incluidos (TDD, petición de la autora).
- `pytest` unitario y de integración con el modelo `simulado` o un cliente guionizado, sin llamadas al proveedor.
- Cada tarea de prueba se escribe primero y debe fallar antes de su tarea de implementación.
- Las bases de juguete se crean en `tmp_path` con `sqlite3`, como en 004 y 005.

**Organización**: por historia de usuario, en el orden de prioridad de spec.md (US1 → US4). Las rutas son relativas a
`artefacto/`, salvo las que empiezan por `../`.

**Commits** (constitución 3.1.0, decisión de la autora del 2026-12-02):
- uno por fase o historia de usuario cerrada, pruebas e implementación juntas y en verde, con sus tareas marcadas `[X]`
  en este archivo;
- uno por lote de ejecuciones con gasto y sus resúmenes;
- el registro previo (T036) en un commit propio **antes** de la primera ejecución de la compuerta;
- el cierre del sprint (T047);
- una etiqueta anotada en el último commit de cada unidad (`s4b/us1`, `s4b/ajuste`, `s4b/preregistro`, `s4b/compuerta`,
  `s4b/cierre`) y su fila en `../historial/HITOS_GIT.md` en el commit de la unidad siguiente.

**Tareas que requieren a la autora**:
- límite en USD y gasto real: T027 y T038;
- decisión de R8 si el ajuste no muestra efecto: T031;
- aprobación del registro previo: T036.

El resto se ejecuta sin clave ni gasto.

**Calidad en cada tarea de código**: sin errores en `uv run ruff check`, `uv run ruff format --check` y `uv run mypy`
(estricto también en `inherit/`), y `uv run pytest` en verde.

**Invariantes de todas las tareas**:
- No cambian:
  - `src/schema_agent/configs/{a0,p,stateful}.py`, `src/schema_agent/configs/prompts/`;
  - `src/schema_agent/agentic/` (incluidos `prompts/` y `expanded.py`);
  - `config/*.toml` y las muestras existentes.
- La copia de SParC y las raíces ampliadas no se modifican.
- Ninguna tarea usa SParC *dev*.
- De CoSQL solo se versionan agregados.
- Ninguna cifra se escribe a mano.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes).
- **[Story]**: historia de usuario a la que pertenece la tarea (US1–US4).

---

## Phase 1: Setup

**Purpose**: paquete y registro vacíos.

- [X] T001 Crear el paquete `src/schema_agent/inherit/` (`__init__.py` con el *docstring* del módulo y la referencia a `specs/006-restricciones/`) y el directorio `src/schema_agent/inherit/prompts/`; añadir `inherit` a la lista estricta de `mypy` en `pyproject.toml`
- [X] T002 Añadir `import schema_agent.inherit.configs` a `_load_builtin()` en `src/schema_agent/configs/base.py`, con su comentario (`# 006: registra A-min-r{1,2,3} y A-min-estado-col-r{1,2,3}`), y crear `src/schema_agent/inherit/configs.py` vacío para que la importación funcione

---

## Phase 2: Foundational (bloquea US1–US3)

**Purpose**: los tipos del modelo de datos, que usan el módulo, el registro y los informes.

- [X] T003 [P] Prueba de tipos en `tests/unit/test_inherit_types.py`:
  - `ConstraintKind` ∈ {`table`, `condition`, `having`, `group`, `order`, `select`};
  - `EnumerationStatus` ∈ {`ok`, `first_turn`, `empty`, `unparseable`, `no_constraints`};
  - `Action` ∈ {`keep`, `drop`, `change`}; `InheritVariant` ∈ {`V1`, `V2`, `V3`};
  - `Enumeration`: «`constraints` no vacía si y solo si `status = ok`» (`ValueError` si no);
  - `InheritedConstraint.text` «no vacío»;
  - `Decision.changes`: un texto «no vacío» por cada `change`;
  - `to_dict()` de cada tipo con las claves de data-model.md.
- [X] T004 Implementar los tipos de T003 en `src/schema_agent/inherit/types.py`: `StrEnum` y `dataclass(frozen=True, slots=True)`, sin cadenas mágicas, como en `state/types.py`

**Checkpoint**: tipos en verde; las historias pueden empezar.

---

## Phase 3: User Story 1 - Módulo y prueba sin gasto (Priority: P1) 🎯 MVP

**Goal**: el módulo integrado en Ag y en Ag+E2 como configuraciones nuevas, ejecutables con el modelo simulado, con el
registro de restricciones y decisiones por turno (FR-001–FR-005, SC-001, SC-002).

**Independent Test**:
- `uv run arnes run --config A-min-r1 --sample s2_tuning_s2026_n3.json --model simulado --level n100 --budget-usd 1`;
- la prueba de integración de T011 para los dos brazos (en Ag+E2, con una fuente de candidatas fija inyectada como en
  `tests/unit/test_agentic_expanded.py`, `FixedSource`: la fuente por *embeddings* llamaría a la API ante una pregunta
  sin caché, y la ejecución por la CLI de Ag+E2 con el modelo simulado no es gratuita; enmienda del 2026-12-08);
- en el registro, cada turno t ≥ 2 con SQL previo analizable tiene `details.inherit.applied` y una decisión por
  restricción;
- ningún turno 1 tiene llamada de decisión.

### Tests for User Story 1 ⚠️ (escribir primero; deben fallar)

- [X] T005 [P] [US1] Prueba de la enumeración (R2, contracts/modulo.md) en `tests/unit/test_inherit_constraints.py`, con un esquema de juguete (`tests/unit/_schemas.py`):
  - **Casos de estado:**
    - turno 1 → `first_turn`;
    - SQL previo vacío → `empty`;
    - SQL que el extractor no califica → `unparseable` con `error`;
    - `SELECT 1` sin tablas → `no_constraints`.
  - **Orden de las restricciones:** tabla(s) → condiciones de WHERE (una por conjunción de primer nivel; `a = 1 OR b = 2`
    es una) → HAVING → GROUP BY completo → ORDER BY + LIMIT → lista SELECT completa.
  - **Ids:** `C1…Cn`, y `R<k>.C<n>` en UNION/INTERSECT/EXCEPT.
  - **Subconsultas:** una subconsulta en WHERE queda dentro de su condición.
  - **Texto:** sin alias de tabla (`T1.name` → `name` calificado por la tabla real).
  - **Determinismo y robustez:** la misma entrada da la misma salida y nunca lanza excepciones.
- [X] T006 [P] [US1] Prueba del parser de la decisión (R5) en `tests/unit/test_inherit_decision.py`:
  - **Válidas:**
    - `C1: keep`, `C2: drop` y `C3: change: age > 30`;
    - tolera espacios, mayúsculas y un bloque de código;
    - con ramas, `R1.C2: keep`.
  - **Inválidas, con su motivo:**
    - falta un id → `missing`;
    - un id que no existe → `extra`;
    - id repetido → `duplicate`;
    - etiqueta desconocida → `label`;
    - `change:` sin texto o respuesta vacía → `empty`.
  - `parse` nunca lanza excepciones.
- [X] T007 [P] [US1] Prueba de `DecisionStep` con un cliente guionizado en `tests/unit/test_inherit_decision.py`:
  - el *prompt* contiene las preguntas anteriores numeradas, el SQL previo, la pregunta actual y la lista
    `Cn: <tipo> <texto>`, y **no** contiene el DDL del esquema;
  - devuelve la `Decision` y la `LLMCall`.
- [X] T008 [P] [US1] Prueba de la sección (R4) en `tests/unit/test_inherit_section.py`:
  - **Inserción:**
    - se inserta justo antes de `Current question:` en los *prompts* reales de A0 y de C-min;
    - un *prompt* sin el anclaje, o con dos, lanza `ValueError`.
  - **Contenido por variante:**
    - V1 nombra conservar, quitar y cambiar, e indica editar el SQL previo;
    - V3 da la decisión sin indicar edición;
    - V2 lista `C1…Cn`, pide decidir y editar, y sustituye la última línea `Answer only with the SQL query, with no
      explanation.` por la instrucción de responder con las líneas de decisión y el SQL en un bloque ```sql.
  - **Extracción:** `extract_sql` obtiene el SQL de una respuesta V2 de ejemplo.
- [X] T009 [P] [US1] Prueba del envoltorio (R1, R6, FR-003, FR-004) en `tests/unit/test_inherit_wrapper.py`, con `FakeClient` o un cliente guionizado y A0 de juguete:
  - **Llamadas por turno:**
    - turno 1: ninguna llamada de decisión y el *prompt* idéntico al de A0;
    - t ≥ 2 en V1 y V3: una llamada de decisión y una de generación, `llm_calls` con las dos y
      `details.inherit` = {`variant`, `enumeration`, `decision`, `applied: true`, `skip_reason: null`,
      `reused: false`, `call`};
    - V2: una sola llamada; la decisión se analiza de su respuesta.
  - **Fallos del módulo:**
    - decisión inválida (V1) → generación con el *prompt* de A0 y `skip_reason = invalid_decision`;
    - decisión inválida en V2 → se conserva el SQL de esa respuesta y `applied: true` con `decision.valid = false`
      (R4, aprobado).
  - **Caché (R6):**
    - una segunda `answer` o `build_prompt` con la misma entrada pero otro `schema_ddl` no repite la llamada y marca
      `reused: true`;
    - `start_dialogue` vacía la caché.
  - **Estimación:** `build_prompt` sin modelo (estimación) usa la cota de longitud máxima (todas `change`) en V1 y V3,
    sin llamar al cliente.
- [X] T010 [P] [US1] Prueba de las configuraciones (contracts/modulo.md, SC-002) en `tests/unit/test_inherit_configs.py`:
  - **Registro:**
    - las seis se registran con `sprint = "S4b"`;
    - `A-min-r{k}` envuelve A0 y `A-min-estado-col-r{k}` envuelve `_CMinWith`, con `full` = `A-min-r{k}` y la misma
      caché.
  - **Huellas:**
    - `params_sha256` igual al de la configuración congelada;
    - `prompt_sha256` = SHA-256 de la huella congelada más las de los textos del módulo (R3).
  - **Regresión:** A-min y A-min-estado-col tienen el mismo `prompt_sha256` y el mismo *prompt* de un turno de
    juguete antes y después de importar `schema_agent.inherit`.
  - **Reserva:** `_reserve` suma `max_call_cost_usd` de la llamada de decisión en V1 y V3 y levanta `BudgetExceeded`
    en el borde.
  - **Respaldo de Ag+E2:** un primer intento vacío o con error escala a `A-min-r{k}`; el turno registra una sola
    llamada de decisión y `reused: true` en el respaldo.
- [X] T011 [P] [US1] Prueba de integración en `tests/integration/test_inherit_configs.py`, con una base de juguete en `tmp_path` y el modelo `simulado`:
  - el ejecutor del arnés (`harness/runner.py`, como `tests/integration/test_run_agentic.py`) completa `A-min-r1`,
    `A-min-r2`, `A-min-estado-col-r1` y `A-min-estado-col-r3`; las dos últimas con `source=FixedSource(...)` inyectada,
    sin red (ninguna prueba crea `CachedEmbedder` ni llama a `gemini_call`);
  - `turns.jsonl` cumple SC-001: los turnos t ≥ 2 analizables tienen restricciones y una decisión por restricción, y
    ningún turno 1 tiene llamada de decisión;
  - `arnes estimate` da una cota no menor que la de la configuración sin módulo.

### Implementation for User Story 1

- [X] T012 [P] [US1] Implementar `ConstraintEnumerator` en `src/schema_agent/inherit/constraints.py` (R2):
  - comprueba primero `SqlElementExtractor.extract(sql).parse_status is ParseStatus.OK`;
  - recorre después el árbol de `sqlglot` (dialecto `sqlite`) del nivel superior y de cada rama de la operación de
    conjuntos;
  - quita los alias de tabla con el mapa alias → tabla real.
  - Hace pasar T005.
- [X] T013 [P] [US1] Escribir `src/schema_agent/inherit/prompts/decision.txt` (inglés, como los *prompts* congelados):
  - entrada: preguntas anteriores numeradas, SQL previo, pregunta actual y lista `{constraints}`, sin esquema;
  - salida: una línea `Cn: keep|drop|change: <new text>` por restricción y nada más.
- [X] T014 [US1] Implementar `DecisionParser` y `DecisionStep` en `src/schema_agent/inherit/decision.py` (R5). Hace pasar T006 y T007.
- [X] T015 [P] [US1] Escribir `src/schema_agent/inherit/prompts/seccion_v1.txt`, `seccion_v2.txt` (con la línea final de V2) y `seccion_v3.txt` según la tabla de R4
- [X] T016 [US1] Implementar `section.py` en `src/schema_agent/inherit/section.py`:
  - inserción en el anclaje único y sustitución de la línea final en V2;
  - render de la decisión (conservar, quitar, cambiar → texto) y cota de longitud máxima.
  - Hace pasar T008.
- [X] T017 [US1] Implementar `InheritWrapper` en `src/schema_agent/inherit/wrapper.py` (R1, R6):
  - el *prompt* y los detalles de `inner` vienen de `_prepare` en C-min y de `build_prompt` en A0;
  - caché por la huella de la entrada sin `schema_ddl`, vaciada en `start_dialogue`;
  - `answer` con una llamada de generación y `details.inherit` según data-model.md.
  - Hace pasar T009.
- [X] T018 [US1] Implementar y registrar las seis configuraciones en `src/schema_agent/inherit/configs.py` (contracts/modulo.md):
  - `A-min-r{k}` = `AgenticConfig(InheritWrapper(ConfigA0))`;
  - `A-min-estado-col-r{k}` = subclase de `AMinStateKeepColumns`:
    - construye el padre con `full=A-min-r{k}`;
    - envuelve `self.inner` con el envoltorio que ya usa `full`;
    - recalcula `prompt_sha256` (R3);
    - amplía `_reserve` con la llamada de decisión.
  - Hace pasar T010.
- [X] T019 [US1] Ejecutar T011 y la ejecución simulada de `A-min-r1` por la CLI sobre la raíz n100 (Ag+E2 por la CLI queda para el ajuste, con gasto). Corregir hasta verde y comprobar que `uv run pytest` completo sigue en verde (regresión de 003–005).
- [X] T020 [US1] Commit de US1 (`S4b US1 (T001–T020): módulo inherit/ y seis configuraciones con prueba simulada`) con las tareas marcadas, `../PLAN_FASES.md` (paso «implementación US1» ✅ y fila del registro) y la etiqueta `s4b/us1`

**Checkpoint**: el módulo funciona con el modelo simulado y no cambia A-min ni A-min-estado-col.

---

## Phase 4: User Story 2 - Ajuste de la variante (Priority: P2)

**Goal**: elegir la variante con datos de ajuste y fijar el tamaño de la compuerta (FR-006–FR-010, SC-003).

**Independent Test**: `arnes inherit-report` sobre las ejecuciones del ajuste da, por variante, EX t ≥ 2, ΔEX con IC,
herencia sobrante y omitida, *tokens*, llamadas y coste por turno, y la variante elegida.

### Tests for User Story 2 ⚠️

- [X] T021 [P] [US2] Prueba de las reglas de herencia (R10) en `tests/unit/test_inherit_heritage.py`:
  - **Casos de juguete:**
    - `overinherited`: tabla o condición del SQL previo que está en la predicción y no en la referencia;
    - `underinherited`: condición común a la referencia y a la referencia anterior que falta en la predicción;
    - turno 1 → ninguna de las dos.
  - **Prueba de datos** (`skipif` si los registros no están en `runs/`): sobre las ejecuciones de R21 reproduce los
    recuentos de `resultados/exploracion/r21/sobreherencia.json` (`herencia_sobrante.A.con_herencia` y
    `herencia_sobrante.B.con_herencia`) y `n.herencia_omitida` de `resultados/exploracion/diseno/diseno.json`.
- [X] T022 [P] [US2] Prueba del informe en `tests/unit/test_inherit_report.py`, con registros sintéticos (`tests/unit/_records.py`):
  - **Emparejamiento:** por `(diálogo, turno)`; error si difieren la muestra, el modelo o la raíz, o si `<run_con>` no
    es `-r{k}` del mismo brazo.
  - **Medidas por configuración:** EX t ≥ 2, QM, IM, EX por posición del turno (1, 2, 3, 4, ≥ 5) con su número de
    turnos, *tokens* de entrada y salida, llamadas, latencia y coste por turno, tasa de aplicación y de fallo del
    módulo, y proporción de turnos t ≥ 2 con EX = 0 y herencia sobrante, omitida y al menos una de las dos (unión).
  - **Medidas por par y conjuntas:**
    - ΔEX con IC de `PairedBootstrap` (10 000 remuestras, semilla 2026);
    - razón de *tokens* Ag+E2 + módulo / Ag + módulo (FR-009);
    - elección de la variante: mayor EX t ≥ 2 y, dentro de 1 pp, menos *tokens* (FR-006), con un caso de empate.
  - **Reproducibilidad:** el mismo informe dos veces (FR-015).
- [X] T023 [P] [US2] Prueba de la potencia (R8) en `tests/unit/test_inherit_report.py`:
  - tabla de n frente a la diferencia mínima detectable con el factor 2,80 de `gate/stats.py`;
  - n recomendado = el menor cuya diferencia mínima detectable es ≤ 2 pp (margen de H1, no la ΔEX del ajuste), con un
    mínimo de 200, o la capacidad (1018) si no se alcanza;
  - ΔEX ≤ 0 → `recomendacion = "decision_autora"`.
- [X] T024 [P] [US2] Prueba de la CLI en `tests/unit/test_cli_inherit.py`:
  - `inherit-report` e `inherit-power` con ejecuciones sintéticas en `tmp_path` escriben `informe.{json,md}` y
    `potencia.json`;
  - no llaman al modelo;
  - los errores de emparejamiento salen con código ≠ 0.

### Implementation for User Story 2

- [X] T025 [US2] Implementar `overinherited` y `underinherited` en `src/schema_agent/inherit/heritage.py`:
  - copian la regla de `resultados/exploracion/r21/sobreherencia.py` (`tables`, `conditions`, `inherited`) y la de
    `resultados/exploracion/diseno/diseno.py` (`r22_conditions` de la referencia y la referencia anterior), sin cambios
    de regla;
  - el *docstring* cita ambos orígenes.
  - Hace pasar T021.
- [X] T026 [US2] Implementar en `src/schema_agent/inherit/report.py`:
  - `TuningReport` (medidas, pares, variante elegida, render `.md` en español);
  - `InheritPower`, reutilizando `PairedBootstrap` y la clase de potencia de `gate/stats.py`.
  - Añadir `inherit-report` e `inherit-power` a `src/schema_agent/cli.py` (contracts/cli.md).
  - Hace pasar T022–T024.
- [X] T027 [US2] **(autora: límites en USD)** Ajuste con gasto (R7, R9):
  1. `uv run arnes estimate` de `A-min-estado-col-r1`, `-r2` y `-r3` en `s2_tuning_s2026_n225.json` con `--level n100`,
     presentar la estimación y pedir el límite por ejecución.
  2. Ejecutar las tres; aplicar `inherit-report` con los pares contra `20261203-234615_A-min-estado-col_train_s2026` para
     elegir la variante.
  3. Estimar y ejecutar `A-min-r{k}` (par contra `20261202-175141_A-min_train_s2026`).
  - Anotar el gasto real.
- [X] T028 [US2] Generar `resultados/restricciones/ajuste/informe.{json,md}` con los cuatro pares y `resultados/restricciones/ajuste/potencia.json` con `inherit-power` (capacidad 1018). El informe declara que las líneas base son ejecuciones anteriores (R7) y que el ajuste es exploratorio.
- [X] T029 [US2] Presentar a la autora: la variante elegida, la ΔEX con IC de los dos brazos, las herencias, el coste por turno y el n recomendado
- [X] T030 [US2] Commit del lote (`S4b US2 (T021–T030): ajuste de las variantes V1–V3 y potencia`) con el código, los informes, las tareas marcadas, `../PLAN_FASES.md` (gasto real) y la etiqueta `s4b/ajuste`; fila de `s4b/us1` en `../historial/HITOS_GIT.md`
- [X] T031 [US2] **(autora, solo si la ΔEX de Ag+E2 es ≤ 0 en todas las variantes; R8)** Registrar la decisión: compuerta con n = 1018, o cierre de la iteración como negativa (en ese caso se salta a US4 con la ruta negativa)

**Checkpoint**: variante y n fijados con datos de ajuste.

---

## Phase 5: User Story 3 - Registro previo y compuerta (Priority: P3)

> **No se ejecuta (2026-12-09).** Ruta negativa de T031: las tres variantes empeoran Ag+E2 en el ajuste y la autora
> cierra la iteración sin compuerta (`resultados/restricciones/ajuste/decision.md`). T032–T041 quedan sin hacer.

**Goal**: veredicto del módulo con criterios fijados antes de ejecutar (FR-011–FR-014, SC-004, SC-005, SC-006).

**Independent Test**:
- el commit de `preregistro.md` precede al `started_at` de las cuatro ejecuciones;
- `arnes inherit-gate` nombra cada criterio con su resultado.

### Tests for User Story 3 ⚠️

- [ ] T032 [P] [US3] Prueba de la muestra en `tests/unit/test_inherit_sample.py`, con datos sintéticos de elegibles y un orden conocido:
  - la función de orden de `resultados/exploracion/s4b/muestra.py` reproduce los 900 primeros de R21 (prueba de datos
    `skipif` sin la raíz de CoSQL);
  - toma los N siguientes;
  - termina con error si N > capacidad o si hay intersección con `r21_cosql_s2026_n900.json`.
- [ ] T033 [P] [US3] Prueba de la compuerta en `tests/unit/test_inherit_gate.py`:
  - **Criterios (FR-013) en los bordes:**
    - límite inferior de la ΔEX = 0 → no se cumple; > 0 → se cumple;
    - proporción de turnos t ≥ 2 con EX = 0 y al menos una herencia (unión; un turno con las dos cuenta una vez)
      igual → no se cumple; menor → se cumple;
    - veredicto `supera` solo si se cumplen los dos.
  - **Informe:** incluye la EX por posición del turno y la latencia por turno de las cuatro configuraciones (FR-008).
  - **Ag:** se informa sin criterio.
  - **Rechazos:** ejecuciones sin `prereg.sha256` igual al del registro, con otra muestra, otro modelo u otra raíz, o
    con otra variante.
  - **Reproducibilidad:** el mismo informe dos veces.
- [ ] T034 [P] [US3] Prueba de la CLI `inherit-gate` en `tests/unit/test_cli_inherit.py` (código ≠ 0 ante un rechazo; sin modelo)

### Implementation for User Story 3

- [ ] T035 [US3] Escribir `resultados/exploracion/s4b/muestra.py`:
  - reutiliza el orden de `resultados/exploracion/r21/muestra.py` (elegibles y puntuables de R21, semilla 2026, rondas
    por base);
  - toma los N de `potencia.json` (T028) tras los 900 primeros y escribe
    `resultados/muestras/s4b_cosql_s2026_n<N>.json`.
  - Hace pasar T032.
  - Ejecutar `uv run arnes check-gold` sobre la muestra con `--data-root datos_externos/cosql_ampliado/n100`.
- [ ] T036 [US3] **(autora: aprobación)** Redactar `specs/006-restricciones/preregistro.md` según data-model.md:
  - la variante y las huellas de las dos configuraciones con módulo;
  - la muestra (SHA-256), la raíz, los criterios de FR-013 (con la definición de unión) y la diferencia mínima
    detectable;
  - el tratamiento de V2 de FR-003, si V2 es la elegida;
  - los archivos congelados;
  - las estimaciones de `arnes estimate` de las cuatro configuraciones y los límites.
  - Commit propio `S4b US3 (T032–T036): registro previo de la compuerta del módulo de restricciones` con la etiqueta
    `s4b/preregistro`, **antes** de cualquier ejecución.
- [ ] T037 [US3] Implementar `GateReport` en `src/schema_agent/inherit/report.py` y `inherit-gate` en `src/schema_agent/cli.py`:
  - comprueba el registro previo con `harness.runner.check_prereg`, como R21;
  - criterios de FR-013 y veredicto en `.json` y `.md`.
  - Hace pasar T033 y T034.
  - No cambia nada de lo congelado por el registro previo (si hiciera falta, la compuerta se invalida y se informa).
- [ ] T038 [US3] **(autora: límites en USD)** Ejecutar con `--prereg specs/006-restricciones/preregistro.md` y `--data-root datos_externos/cosql_ampliado/n100`, en este orden: `A-min`, `A-min-r{k}`, `A-min-estado-col` y `A-min-estado-col-r{k}`. Reanudar con el mismo `--run-id` si se agota un límite y anotar el gasto real.
- [ ] T039 [US3] Generar `resultados/restricciones/compuerta/informe.{json,md}` con `inherit-gate` y comprobar que lo versionado de CoSQL son solo agregados (SC-006): sin preguntas ni SQL
- [ ] T040 [US3] Presentar el veredicto a la autora tal cual, sin segunda ronda (FR-013)
- [ ] T041 [US3] Commit del lote (`S4b US3 (T037–T041): compuerta del módulo de restricciones en CoSQL sin R21`) con el código, el informe, `../PLAN_FASES.md` (gasto y veredicto) y la etiqueta `s4b/compuerta`; filas de `s4b/ajuste` y `s4b/preregistro` en `../historial/HITOS_GIT.md`

**Checkpoint**: veredicto con registro previo.

---

## Phase 6: User Story 4 - Cierre del sprint y documentos vivos (Priority: P4)

**Goal**: iteración 4 en la tesis con cifras generadas y documentos vivos al día (SC-007).

**Independent Test**: `make cifras-s4b && make tesis` sin referencias indefinidas.

- [X] T042 [P] [US4] Escribir `../analysis/src/tesis/cifras_s4b.py`:
  - lee `resultados/restricciones/{ajuste,compuerta}/informe.json` (o solo el de ajuste en la ruta negativa de T031);
  - escribe `../latex/tesis/cifras_s4b.tex` con macros `\sCuatroB…`, sin dígitos en los nombres.
  - Añadir el objetivo `cifras-s4b` a `../Makefile` y `\input{cifras_s4b}` a `../latex/tesis/main.tex`.
- [X] T043 [US4] Redactar la iteración 4 en `../latex/tesis/capitulos/05-implementacion.tex` (§4.3, tras la iteración 3; estilo impersonal):
  - los nombres de tesis de las configuraciones con módulo (Ag+R y Ag+E2+R), también en la tabla de
    `sec:mvp-niveles`;
  - qué se probó: el módulo y las variantes;
  - el ajuste; el registro previo y la compuerta;
  - el veredicto y su consecuencia (entra o no en Ag\* y Ag\*+E en S5);
  - la posible contaminación de CoSQL y SParC en el modelo como limitación (principio III);
  - con macros solamente.
  - Actualizar `tab:mvp-diseno` y `tab:mvp-sintesis` si cambian.
- [X] T044 [US4] Actualizar `../README.md` (estado: S4b cerrado, órdenes `inherit-*`) y `../PLAN_FASES.md` (S4b ✅, siguiente: S4c `007-valores-ejemplos`)
- [X] T045 [US4] `make cifras-s4b && make tesis`, comprobando el código de salida y que el registro no tiene referencias indefinidas ni cifras escritas a mano en el texto nuevo

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T046 [P] Repasar `quickstart.md` contra las órdenes reales (nombres, opciones, rutas) y corregir lo que haya cambiado
- [X] T047 Commit de cierre (`S4b cierre (T042–T047): iteración 4 en la tesis y documentos vivos`) con la etiqueta `s4b/cierre`; fila de `s4b/compuerta` en `../historial/HITOS_GIT.md`

---

## Dependencies & Execution Order

- **Setup (T001–T002) → Foundational (T003–T004) → US1 → US2 → US3 → US4 → Polish.** El commit de US1 (T020) incluye
  también Setup y Foundational.
- US2 necesita las configuraciones de US1, y US3 la variante y el n de US2. Las historias son secuenciales por diseño:
  el registro previo depende del ajuste.
- Dentro de cada historia: pruebas (fallan) → implementación → ejecución → commit.
- T031 solo se ejecuta si el ajuste no muestra efecto; su ruta negativa salta US3 y va a US4.
- T036 (commit del registro previo) va **antes** de T038; T037 puede hacerse antes o después del registro previo,
  siempre que no cambie lo que este congela.

## Parallel Opportunities

- **US1:**
  - pruebas T005–T011 en paralelo (archivos distintos);
  - después, T012, T013 y T015 en paralelo;
  - T014 → T016 → T017 → T018 en serie (dependen entre sí).
- **US2:** pruebas T021–T024 en paralelo; T025 y T026 en serie con sus pruebas.
- **US3:** pruebas T032–T034 en paralelo.
- **US4:** T042 en paralelo con la redacción de T043 (las macros se enlazan al final).

## Implementation Strategy

1. **MVP = US1:** módulo y configuraciones probados sin gasto. Se detiene para que la autora revise el registro
   simulado antes de gastar.
2. **US2:** ajuste con unos 2 USD (R9), con límites de la autora. Se presenta la variante y el n antes del registro
   previo.
3. **US3:** registro previo aprobado y en un commit; después la compuerta (≤ 10 USD con n = 1018). El veredicto se
   informa tal cual.
4. **US4:** tesis y documentos vivos; cierre.
