# Contrato: flujo agéntico mínimo (`schema_agent.agentic`)

## `AgenticConfig(Configuration)`

Envoltorio sobre una configuración de una llamada (R1). Cumple el contrato `Configuration` de 002 sin cambiarlo.

| Miembro                 | Valor o comportamiento                                                                     |
|-------------------------|--------------------------------------------------------------------------------------------|
| constructor             | `AgenticConfig(inner, executor, corrector, extractor_for, client)`; `extractor_for: db_id → SqlElementExtractor` |
| `name`                  | `"A-min"` (envuelve `ConfigA0`) o `"A-min-estado"` (envuelve `CMin`); `sprint = "S3"`      |
| `version`               | `"1"`                                                                                      |
| `uses_predicted_sql`    | `True`                                                                                     |
| `params_sha256`         | el de `inner` (A-min: el de A0; A-min-estado: el de `config/estado.toml`)                  |
| `prompt_sha256`         | huella de (huella del *prompt* de `inner`, huella de `correccion.txt`) (R5)                |
| `start_dialogue(db_id)` | delega en `inner`, fija la base del ejecutor y construye el extractor con `extractor_for(db_id)` |
| `build_prompt(ti)`      | delega en `inner` (para `estimate`)                                                         |
| `correction_prompt_bound(ti)` | *prompt* de corrección con el SQL previo de referencia y un mensaje tipo (R7)         |
| `answer(ti)`            | método plantilla, abajo                                                                    |

### `answer(ti)` (FR-002–FR-004, FR-009)

Invoca el grafo compilado de `agentic/graph.py` (R12): `generate` → `execute` → arista condicional (`trigger_of`) →
`correct` → `execute` → `choose`, o `execute` → `choose` sin disparo. Los caminos del grafo equivalen a estos pasos:

1. `out1 = inner.answer(ti)`; `first = Attempt(out1.sql, executor(db_id, out1.sql), parse_ok)`, con `parse_ok = extractor.extract(sql).parse_status == ParseStatus.OK`.
2. `trigger = trigger_of(first.execution, first.sql)`; si es `None`, `final = first.sql`, `reason = first_ok`.
3. Si hay disparo: una llamada con `corrector.build(inner.build_prompt(ti), first.sql, message)`; el SQL se extrae
   como en A0; `second = Attempt(...)`; `final, reason = choose_final(first, second)`.
4. Devuelve `ConfigOutput(sql=final, raw_response=<última respuesta>, llm_calls=out1.llm_calls + [corrección],
   details={**out1.details, "agentic": AgenticTurn(...).to_dict()})`.

Antes del paso 1, `_reserve` comprueba `spent + cota(generación) + cota(corrección) ≤ límite`, con
cota(generación) = `client.max_call_cost_usd(tokens del prompt de generación)` y cota(corrección) =
`client.max_call_cost_usd(tokens del prompt de generación + tokens del bloque con marcadores vacíos + 512)` (el bloque
con la etiqueta de disparo más larga); si no se cumple, `BudgetExceeded` sin ninguna llamada. Si la generación no cabe
en la ventana de contexto, no se reserva: la llamada levanta `ContextOverflow` sin coste y el arnés registra el turno,
como en A0. Si el primer SQL y el mensaje superan los 512 *tokens* y la corrección ya no cabe en el límite, el turno
se detiene a medias y su gasto se registra en `Run.partial_turn_usd` (FR-018).

Nunca más de una corrección por turno. El estado de A-min-estado no se actualiza dentro del turno: el del turno
siguiente se reconstruye en `inner` desde `previous_predicted_sql`, que el arnés rellena con `final` (FR-007).

## Funciones puras (`steps.py`)

- `trigger_of(execution, sql) -> CorrectionTrigger | None`: SQL vacío o `ok = False` → `error` (o `timeout` si
  `timed_out`); `ok = True` sin filas → `empty`; en otro caso `None`.
- `choose_final(first, second) -> tuple[str, FinalReason]` (FR-004): `second.sql == first.sql` → `no_change`;
  `second.sql` vacío o `not parse_ok` → `kept_first_corrected_unparsable`; `second.execution.ok = False` →
  `kept_first_corrected_failed`; vacío tras disparo `empty` → `kept_first_corrected_empty`; en otro caso `corrected`.

## `Executor` (Protocol)

`__call__(db_id: str, sql: str) -> Execution`. Implementación por defecto: `execute(db_path(db_id), sql, timeout_s=30.0)`
de `harness/sql_exec` (solo lectura). Las pruebas inyectan un ejecutor simulado.

## `CorrectionPrompt`

Carga `agentic/prompts/correccion.txt` (marcadores `{first_sql}`, `{trigger}`, `{message}`) y expone `sha256` y
`build(generation_prompt, sql, trigger, message) -> str` = *prompt* de generación + bloque (R2).
