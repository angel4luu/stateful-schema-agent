# Research: MVP-agente (004)

Decisiones técnicas del plan. Cada una: decisión, razón y alternativas. Las cifras citadas proceden de archivos del
repositorio que se indican.

## R1. Composición en lugar de herencia: un envoltorio agéntico sobre A0 y C-min

- **Decisión:** `AgenticConfig` envuelve una configuración de una llamada ya construida (A0 o C-min) y le añade el
  bucle de ejecución y corrección. A-min = `AgenticConfig(ConfigA0)`; A-min + estado = `AgenticConfig(CMin)`. Las
  clases de 003 se usan sin tocar su código (`configs/a0.py`, `configs/stateful.py` y `configs/prompts/` quedaron
  congelados por el registro previo de 003, commit `6ba03ec`).
- **Razón:** FR-001 y FR-003 exigen que las dos configuraciones agénticas difieran solo en lo que difieren A0 y C-min;
  con un único envoltorio, esa diferencia es literalmente la configuración envuelta (R14: estrategias, inyección por
  constructor). El bucle se escribe una vez (FR-017).
- **Alternativas:** subclases `AMin(ConfigA0)` y `AMinState(CMin)` (duplican el bucle o exigen un *mixin* que toca la
  plantilla de `StatefulConfig`); un bucle dentro del arnés (mezclaría configuración y arnés y obligaría a cambiar el
  contrato de 002).

## R2. Contenido de la llamada de corrección: el *prompt* de generación más un bloque de corrección

- **Decisión:** la llamada de corrección envía el mismo *prompt* de generación del turno (obtenido con
  `build_prompt` de la configuración envuelta) seguido de un bloque fijo (`agentic/prompts/correccion.txt`) con el SQL
  del primer intento y el mensaje de error, de tiempo agotado o de resultado vacío, y la instrucción de devolver un
  único SQL corregido.
- **Razón:** así la corrección ve el mismo esquema (completo en A-min, restringido en A-min + estado), el mismo
  historial y, en A-min + estado, el mismo bloque de estado que la generación; la diferencia entre los dos brazos
  agénticos sigue siendo solo la de A0 frente a C-min (FR-003, FR-006). Quitar el historial impediría corregir
  preguntas dependientes del contexto. **Requiere ajustar la redacción de FR-005**, que enumeraba solo pregunta, SQL,
  mensaje y esquema (enmienda aprobada por la autora el 2026-12-02 y ya incorporada en FR-005).
- **Alternativas:** *prompt* de corrección mínimo (pregunta + esquema + SQL + error; pierde el contexto del diálogo y
  el bloque de estado, de modo que la corrección de A-min + estado no usaría el estado); conversación de varios mensajes
  (el cliente actual es de una sola entrada de texto; no aporta nada al diseño).

## R3. Disparo de la corrección y regla del SQL final

- **Decisión:** `CorrectionTrigger` (StrEnum) = `error`, `timeout`, `empty`; se evalúa con la misma función de
  ejecución en solo lectura del arnés (`harness/sql_exec.execute`, límite de 30 s), inyectada en el constructor como un
  ejecutor `(db_id, sql) → Execution`. SQL vacío del primer intento = `error` («sin SQL»). La regla de FR-004 es una
  función pura `choose_final(first, corrected) → FinalChoice` con su motivo (`first_ok`, `corrected`,
  `kept_first_corrected_failed`, `kept_first_corrected_unparsable`, `kept_first_corrected_empty`, `no_change`).
- **Razón:** el arnés vuelve a ejecutar el SQL final para puntuar (como en 002), de modo que la ejecución interna solo
  decide el disparo; usar la misma función y el mismo límite evita discrepancias. La función pura se prueba sin modelo
  (SC-001).
- **Alternativas:** devolver la ejecución al arnés para no repetirla (exige cambiar el contrato de `ConfigOutput`; el
  coste de repetir una consulta en solo lectura es despreciable).

## R4. Analizabilidad del SQL corregido

- **Decisión:** «no analizable» se decide con el extractor de elementos de 003 (`SqlElementExtractor`, estado
  `ParseStatus`), el mismo que alimenta el estado; en A-min, que no tiene estado, se usa igualmente para aplicar la
  regla de forma idéntica en los dos brazos.
- **Razón:** una sola definición de «analizable» en los dos brazos (FR-006).

## R5. Identidad de la ejecución y reanudación

- **Decisión:** `AgenticConfig` expone `name`, `version = "1"`, `uses_predicted_sql = True`, `params_sha256` (el de
  la configuración envuelta) y un `prompt_sha256` que combina la huella del *prompt* envuelto y la de
  `correccion.txt`; así el arnés rechaza reanudar si cambia cualquiera de los dos (002, FR-021). Las llamadas al modelo
  del turno (generación y, si la hay, corrección) van en `ConfigOutput.llm_calls`, y el registro de cada paso en
  `details["agentic"]` (FR-009).
- **Nombres:** `A-min` y `A-min-estado` (sin espacios ni «+», por las carpetas de ejecución y la línea de órdenes);
  en la tesis se escriben «A-min» y «A-min + estado».

## R6. Muestra de estimación: todo el grupo de ajuste con la maquinaria de 003

- **Decisión:** `arnes sample --group tuning --n 225 --seed 2026` (función `write_or_check_group` de 003). La capacidad
  registrada del grupo de ajuste es 103 diálogos de ≥ 4 turnos y 122 de 3 turnos (`resultados/muestras/s2_grupos_s2026.json`),
  y `draw_group_sample` toma primero los de ≥ 4 turnos y después los de 3; con n igual a la capacidad, la muestra es el
  grupo completo. El *script* comprueba la cifra al construirla.
- **Razón:** no hace falta código nuevo; la muestra queda con semilla, criterios y huella (FR-011). Contiene los 60
  diálogos de ajuste de S2, lo que se declara como limitación.

## R7. Estimación de coste con la corrección

- **Decisión:** `harness/estimate.py` admite un método opcional `correction_prompt_bound(turn_input)` en la
  configuración: si existe, se cuentan también los *tokens* de una corrección por turno (con el SQL de referencia como
  primer intento aproximado y un mensaje de error tipo) y la estimación informa tres cifras: sin correcciones, con una
  corrección en cada turno (cota) y la cota superior de salida. `harness/` no está congelado.
- **Razón:** FR-010 y SC-005: la autora fija el límite con la cota que contempla la corrección.

## R8. Análisis 2 × 2 sin tocar `gate/`

- **Decisión:** módulo nuevo `factorial/` que importa (sin modificar) `gate/stats.py` (`PairedBootstrap`, `Ratio`,
  `Interval`), `gate/measures.py` (`by_dialogue`, `dialogue_ratio`, `paired`, `pct`, `cost_per_turn`) y `gate/g1.py`
  (recuerdo de tablas). Añade `ContrastBootstrap` para la interacción: remuestreo pareado por diálogo de las cuatro
  ejecuciones a la vez, con la diferencia de diferencias en pp (misma semilla 2026 y 10 000 remuestras).
- **Razón:** `gate/` quedó congelado por el registro previo de 003; la interacción necesita remuestrear los cuatro
  brazos juntos, cosa que `PairedBootstrap` (dos brazos) no hace.
- **Alternativas:** aproximar el intervalo de la interacción combinando errores típicos (supone independencia entre
  contrastes que comparten diálogos; incorrecto).

## R9. Regla de rescate y compuerta G′

- **Decisión:** `RescueRule` (FR-013) y `RescueGate` (FR-015) en `factorial/`, con sus umbrales como constantes con
  nombre y probados con registros sintéticos. G1(b) y la procedencia reutilizan la lógica de 003 sobre A-min-estado
  (estado reconstruido desde los SQL finales).
- **Razón:** la decisión sale del *script* (US2, escenario 2; SC-003).

## R10. Órdenes de la línea de órdenes y cifras para la tesis

- **Decisión:** `arnes factorial --runs <A0> <C-min> <A-min> <A-min-estado>` (informe de estimación y regla de rescate,
  sin modelo) y `arnes rescue-gate --runs … --prereg …` (solo si se activa el rescate). Las macros del capítulo IV las
  genera `latex/tesis/cifras_s3.tex` con un *script* análogo a `cifras_s1` (`make cifras-s3`).
- **Razón:** mismas convenciones que 002 y 003.

## R11. Pruebas

- **Decisión:** pruebas primero (deben fallar antes de implementar): bucle y regla del SQL final con un modelo simulado
  programable (`llm/fake.py`) y un ejecutor simulado; reanudación con corrección a mitad; identidad de la ejecución;
  procedencia; `ContrastBootstrap` contra un cálculo directo en un caso pequeño; `RescueRule` y `RescueGate` con
  registros sintéticos en los bordes de cada umbral. `ruff`, `ruff format --check` y `mypy` estricto en `agentic/` y
  `factorial/`.

## R12. El flujo como grafo de LangGraph (referencia del flujo; R3 y contracts/agentic.md describen sus caminos)

- **Decisión (de la autora, 2026-12-02):** el bucle de A-min se implementa como un `StateGraph` de LangGraph (licencia
  MIT) con los nodos `generate`, `execute`, `correct` y `choose` y una única arista condicional tras `execute`
  (`trigger_of` → `correct` o `choose`); `correct` vuelve a `execute` una sola vez y después pasa a `choose`. El grafo
  se compila una vez por configuración en `agentic/graph.py` y `AgenticConfig.answer()` lo invoca en cada turno.
- **Salvaguardas** para que el marco no altere la evaluación (principio III):
  - los nodos llaman al `LLMClient` propio (`client.generate`), no a modelos de LangChain, de modo que cada llamada
    pasa por la comprobación del límite de gasto, los reintentos y el registro de *tokens* y coste del arnés;
  - sin *checkpointer* de LangGraph: la reanudación sigue siendo la del arnés de 002 (por turno, desde `turns.jsonl`);
  - el estado del grafo es un `TypedDict` cuyos valores son los objetos inmutables de data-model.md (`Attempt`,
    `CorrectionStep`); cada nodo devuelve una actualización, sin modificar en el sitio;
  - `recursion_limit` del grafo fijado al número de nodos del camino más largo, y una prueba que comprueba la
    topología (nodos y aristas) y que nunca hay más de una corrección;
  - versión de `langgraph` fijada en `uv.lock` y registrada en `run.json` junto a las demás huellas.
- **Razón:** estructura de agente reconocible y declarativa, que la tesis puede presentar como grafo y que el agente
  completo de S3 (selección de herramientas en varios pasos) puede ampliar con nodos y aristas en lugar de reescribir
  el bucle. La figura del flujo en la tesis se genera desde la topología del grafo compilado (`get_graph()`), de modo
  que coincide con el código.
- **Alternativas:** bucle propio en Python con pasos con nombre (menos dependencias; descartado por la autora en favor
  de una base de agente común para S3); modelos y herramientas de LangChain (descartados: duplicarían la contabilidad
  de llamadas y el control del gasto del arnés).

## R13. Pruebas de humo con el modelo real (T029) y congelación del bloque de corrección (T030)

- **Pruebas de humo (2026-12-02, `gemini-2.5-flash-lite`, grupo de confirmación, fuera del ajuste; sin leer
  métricas):** muestra de 5 diálogos (23 turnos; límite 0,05 USD por ejecución; gasto 0,001051 USD en A-min y
  0,001270 USD en A-min-estado), sin ningún disparo; se amplió a 30 diálogos (123 turnos; límite 0,25 USD; gasto
  0,007588 USD en A-min y 0,008046 USD en A-min-estado) para que la corrección llegara al modelo. Disparos: 9 en A-min
  y 7 en A-min-estado, todos por resultado vacío (ningún error ni tiempo agotado); motivos `no_change` 9 en A-min y
  5 + 1 `corrected` + 1 `kept_first_corrected_failed` en A-min-estado. Todas las respuestas de corrección son SQL
  analizable sin explicaciones (en bloque de código o sin él); `partial_turn_usd` = 0 y `deps` registrado. Las
  ejecuciones no se versionan.
- **Congelación (T030):** el bloque `src/schema_agent/agentic/prompts/correccion.txt` queda congelado sin cambios de
  formato, con huella SHA-256 `dfc5144233d5d0565660943b1ca3c1ea1fcd16c2f36bf762d8f6c80be6400725`. Observación sin
  ajuste (FR-005 solo admite arreglos de formato): el modelo tiende a repetir la consulta cuando el resultado está
  vacío.

## R14. Estimación 2 × 2 en el grupo de ajuste completo (T032)

- **Ejecuciones (2026-12-02, `gemini-2.5-flash-lite`, `s2_tuning_s2026_n225.json`, 780 turnos cada una; límites
  aprobados por la autora: 0,50 USD en A0 y C-min, 1,00 USD en A-min y A-min-estado):**

  | Configuración | Ejecución                                  | Gasto real (USD) | `partial_turn_usd` |
  |---------------|--------------------------------------------|------------------|--------------------|
  | A0            | `20261202-102726_A0_train_s2026`           | 0,052231         | 0                  |
  | C-min         | `20261202-104220_C-min_train_s2026`        | 0,052820         | 0                  |
  | A-min         | `20261202-105516_A-min_train_s2026`        | 0,056194         | 0                  |
  | A-min-estado  | `20261202-111324_A-min-estado_train_s2026` | 0,056640         | 0                  |

  Total 0,217886 USD; las cuatro en estado `completed`, sin desbordamientos de contexto ni tiempos agotados.
  Resúmenes en `resultados/<ejecución>/resumen.json`.

## R15. Informe 2 × 2 (T033; exploratorio, sin veredicto)

Informe: `resultados/factorial/s2_tuning_s2026_n225_gemini-2.5-flash-lite/` (`arnes factorial`; cifras de
`informe.json`). EX de los turnos t ≥ 2, *bootstrap* pareado por diálogo (10 000 remuestras, semilla 2026):

| Efecto                                          | Diferencia (pp) | IC 95 % (pp)     |
|-------------------------------------------------|-----------------|------------------|
| Agente: A-min − A0                              | +1,44           | +0,18 a +2,94    |
| Estado dentro del agente: A-min-estado − A-min  | +1,44           | −1,99 a +4,80    |
| Estado en una llamada (referencia): C-min − A0  | +0,90           | −2,38 a +4,25    |
| Interacción (diferencia de diferencias)         | +0,54           | −0,73 a +1,97    |

- **Regla de rescate (FR-013):** no se activa (+1,44 pp < +4,0 pp y límite inferior −1,99 ≤ 0).
- **Correcciones:** A-min 46 disparos de 780 turnos (5,90 %; 39 por resultado vacío y 7 por error), 7 SQL cambiados
  (incorrecto → correcto 4, correcto → incorrecto 0); A-min-estado 45 (5,77 %; 37 y 8), 9 cambiados (6 y 0).
- **G1(b)** de A-min-estado 98,74 %; **procedencia** del estado 100 %.
- La muestra contiene el ajuste de S2 (también en la referencia C-min − A0), por lo que las cifras son exploratorias.
- **Decisión de la autora (2026-12-02):** el rescate no se activa y el grupo de rescate queda sin tocar (fase 5,
  T034–T041, omitida). El aporte principal pasa a ser el sistema combinado agente + estado; el efecto del agente se
  informa como resultado exploratorio favorable. El estado se medirá donde su mecanismo puede rendir (esquemas
  grandes) en la *feature* 005: SParC con esquemas ampliados con tablas de distracción y un segundo conjunto de
  código y datos abiertos, con la eficiencia (*tokens* por turno con EX no inferior) como métrica principal.
