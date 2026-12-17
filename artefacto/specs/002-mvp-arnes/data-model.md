# Data Model: MVP — arnés de evaluación multiturno

Entidades de la especificación (Key Entities) con sus campos. Los nombres de campo van en inglés, como el código.

## Dialogue (Diálogo)

| Campo | Tipo | Regla |
|---|---|---|
| `split` | `"train"` \| `"dev"` | MVP: solo `train` (FR-004) |
| `index` | int | Posición en el JSON de SParC; identifica el diálogo junto con `split` |
| `db_id` | str | Base del diálogo |
| `questions` | list[str] | `interaction[i].utterance`, en orden |
| `gold_sql` | list[str] | `interaction[i].query`; nunca entra en la entrada del turno (FR-005) |

## Sample (Muestra)

| Campo | Tipo | Regla |
|---|---|---|
| `split`, `seed`, `n` | str, int, int | `train`, 2026, 20 |
| `source_sha256` | str | Huella de `train.json`; si no coincide, la carga falla |
| `dialogues` | list[{`index`, `db_id`, `n_turns`}] | Un diálogo por base; `db_id` únicos (FR-004) |

## TurnInput (Entrada del turno)

La construye el arnés; cada configuración toma lo que usa (aclaración 1).

| Campo | Tipo | Regla |
|---|---|---|
| `turn` | int | 1..n |
| `previous_questions` | list[str] | Preguntas 1..t−1 |
| `previous_predicted_sql` | list[str] | Consultas producidas 1..t−1 (vacía si un turno no produjo SQL); nunca las de referencia |
| `question` | str | Pregunta t |
| `schema_ddl` | str | `CREATE TABLE` de la base (R8), igual para todas las configuraciones |
| `db_id` | str | |

## ConfigOutput (Salida de la configuración)

| Campo | Tipo | Regla |
|---|---|---|
| `sql` | str | Puede ser vacía (caso límite) |
| `raw_response` | str | Texto completo del modelo |
| `llm_calls` | list[LLMCall] | En P, exactamente una |

## LLMCall

| Campo | Tipo | Regla |
|---|---|---|
| `model`, `model_version` | str | Tal como los devuelve el proveedor |
| `input_tokens`, `output_tokens` | int | De la respuesta del proveedor (salida incluye razonamiento interno, si lo hay) |
| `latency_s` | float | |
| `cost_usd` | float | Con `config/precios.toml` |
| `retries` | list[{`error`, `wait_s`}] | Fallos transitorios; no cuentan como intentos del agente |

## TurnRecord (Turno, una línea de `turns.jsonl`)

| Campo | Tipo | Regla |
|---|---|---|
| `run_id`, `dialogue_index`, `db_id`, `turn` | | Clave única (`run_id`, `dialogue_index`, `turn`) |
| `input` | TurnInput sin `schema_ddl` (se guarda su huella) | Prueba de historial predicho (SC-001) |
| `output` | ConfigOutput | |
| `gold_sql` | str | Solo para métricas |
| `execution` | {`ok`, `rows` (≤ 100), `error`, `elapsed_s`, `timed_out`} | Límite de 30 s (FR-006) |
| `status` | `ok` \| `empty_sql` \| `context_overflow` | Los fallos no detienen el diálogo |
| `qm`, `ex` | 0 \| 1 | Del adaptador del código oficial; `qm_parse_failed` cuenta las predicciones no analizables |
| `turn_group` | `1`..`4` \| `>4` | Grupos oficiales (aclaración 2) |

## Run (Ejecución, `run.json`)

| Campo | Tipo | Regla |
|---|---|---|
| `run_id` | str | `<fecha>_<config>_<split>_s<seed>` |
| `config`, `config_version`, `prompt_sha256` | str | |
| `model`, `model_version`, `decoding` | str, str, dict | Temperatura 0 y demás parámetros (FR-011, FR-012) |
| `sample` | ruta + huella | |
| `budget_usd`, `estimated_cost_usd`, `estimated_cost_upper_usd`, `spent_usd` | float | `spent_usd` ≤ `budget_usd` (SC-006) |
| `started_at`, `updated_at` | ISO 8601 | |
| `state` | ver transiciones | |
| `eval_code` | {`repo`, `commit`} | `test-suite-sql-eval`, `e97acc5` |

**Transiciones de `state`:** `planned` → (confirmación) → `running` → `completed`; `running` → `stopped_budget` |
`stopped_error` | `interrupted`; cualquiera de estos tres → (reanudar) → `running`. `planned` → (cancelación) →
`cancelled`.

## MetricsSummary (Resumen de métricas, `resultados/<run_id>/resumen.json`, versionado)

| Campo | Tipo | Regla |
|---|---|---|
| `qm`, `im`, `ex` | {`correct`, `total`, `pct`} | IM = `joint_all` de la evaluación oficial |
| `by_turn_group` | {grupo: {`qm`, `ex`, `n_turns`}} | Grupos 1, 2, 3, 4, > 4 con su número de turnos |
| `cost` | {`input_tokens`, `output_tokens`, `usd`, `estimated_usd`} | |
| `run` | metadatos de `run.json` sin rutas locales | |
| `counts` | {`empty_sql`, `context_overflow`, `exec_errors`, `timeouts`, `qm_parse_failed`} | |
| `limitations` | list[str] | Incluye siempre la posible contaminación de SParC en el entrenamiento del modelo (constitución, principio III) |

## RunLock (bloqueo de ejecución, `runs/.lock`)

| Campo | Tipo | Regla |
|---|---|---|
| `run_id`, `pid`, `started_at` | str, int, ISO 8601 | Solo una ejecución en curso (FR-018); si el PID ya no existe, el bloqueo se considera abandonado y la ejecución queda como `interrupted` |

La interfaz no tiene entidades propias (FR-016): muestra `Run`, `TurnRecord` y `MetricsSummary`.
