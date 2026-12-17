# Data Model: 006-restricciones

Entidades del módulo, de su registro por turno y de los informes. Los nombres de código van en inglés; los campos del
JSON del registro, también (como en 003–005).

## InheritedConstraint (`inherit/constraints.py`)

| Campo | Tipo | Regla |
|---|---|---|
| `id` | str | `C1…Cn`; con operación de conjuntos, `R<k>.C<n>` |
| `kind` | `ConstraintKind` | `table`, `condition`, `having`, `group`, `order`, `select` (R2) |
| `text` | str | SQL del nodo según `sqlglot` (dialecto `sqlite`), sin alias de tabla; no vacío |
| `branch` | int \| None | Rama de la operación de conjuntos; `None` sin operación |

## Enumeration

| Campo | Tipo | Regla |
|---|---|---|
| `status` | `EnumerationStatus` | `ok`, `first_turn`, `empty`, `unparseable`, `no_constraints` |
| `previous_sql` | str | `previous_predicted_sql[-1]` (historial predicho) |
| `constraints` | tuple[InheritedConstraint, ...] | No vacía si y solo si `status = ok` |
| `error` | str \| None | Mensaje del analizador si `unparseable` |

## Decision (`inherit/decision.py`)

| Campo | Tipo | Regla |
|---|---|---|
| `labels` | dict[str, `Action`] | `keep`, `drop` o `change`; una por id de la enumeración |
| `changes` | dict[str, str] | Texto nuevo de cada `change`; no vacío |
| `valid` | bool | `False` si falta, sobra o se repite un id, o hay una etiqueta desconocida |
| `reason` | str \| None | Motivo de invalidez (`missing`, `extra`, `duplicate`, `label`, `empty`) |
| `raw` | str | Respuesta del modelo tal cual |

## InheritVariant

| Valor | Llamada aparte | Sección | Instrucción final |
|---|---|---|---|
| `V1` | sí | `seccion_v1.txt` (decisión + edición) | congelada |
| `V2` | no | `seccion_v2.txt` (lista + decidir y editar) | líneas de decisión + ```sql |
| `V3` | sí | `seccion_v3.txt` (decisión, sin edición) | congelada |

## Registro por turno (`details.inherit` en `turns.jsonl`)

| Campo | Tipo | Regla |
|---|---|---|
| `variant` | str | `V1`, `V2` o `V3` |
| `enumeration` | objeto | `Enumeration` serializada |
| `decision` | objeto \| null | `Decision`; `null` si el módulo no se aplicó |
| `applied` | bool | `True` si la sección entró en la generación (FR-003) |
| `skip_reason` | str \| null | `first_turn`, `empty`, `unparseable`, `no_constraints`, `invalid_decision` |
| `reused` | bool | `True` en el respaldo de Ag+E2 (decisión leída de la caché, R6) |
| `call` | objeto \| null | `LLMCall` de la decisión (V1, V3): *tokens*, latencia, coste |

La llamada de decisión también va en `llm_calls` del turno, de modo que los *tokens* y el coste por turno del arnés la
incluyen sin cambios (FR-004).

## Informe de ajuste (`resultados/restricciones/ajuste/informe.{json,md}`)

Por configuración:
- EX en t ≥ 2, QM e IM;
- EX por posición del turno (1, 2, 3, 4, ≥ 5), con el número de turnos de cada posición (principio III);
- *tokens* de entrada y salida, llamadas, latencia (suma de `latency_s` de las llamadas) y coste por turno;
- tasa de aplicación y de fallo del módulo;
- proporción de turnos t ≥ 2 con EX = 0 y herencia sobrante, con herencia omitida y con al menos una de las dos (unión;
  medida de FR-013).

Por par (con módulo, sin módulo): la ΔEX en t ≥ 2 con su IC 95 %.

Además:
- la razón de *tokens* de entrada Ag+E2 + módulo / Ag + módulo (FR-009);
- la variante elegida con la regla de FR-006;
- los `run_id` y las huellas de la muestra y de la raíz.

Exploratorio: sin veredicto.

## Potencia (`resultados/restricciones/ajuste/potencia.json`)

Contiene:
- el error típico de la ΔEX de Ag+E2 en el ajuste, el objetivo (2 pp) y la capacidad (1018);
- la tabla de n frente a la diferencia mínima detectable;
- el n recomendado con la regla de R8.

## Registro previo (`specs/006-restricciones/preregistro.md`)

Contiene:
- la variante y las dos configuraciones con sus huellas;
- la muestra (archivo, SHA-256, n, semilla) y la raíz `cosql_ampliado/n100`;
- los criterios de FR-013 y los límites en USD;
- los archivos congelados desde su commit.

Las ejecuciones de la compuerta llevan `--prereg` con su SHA-256.

## Informe de la compuerta (`resultados/restricciones/compuerta/informe.{json,md}`)

Contiene:
- las medidas del informe de ajuste para las cuatro configuraciones;
- `criterios`:
  - `delta_ex_lower_gt_0` y `heritage_share_lower`, cada uno con su valor y si se cumple;
  - `veredicto`: `supera` / `no supera`;
- `ag`: la ΔEX de Ag con su IC, sin criterio;
- el SHA-256 del registro previo.
