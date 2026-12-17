# Análisis C: búsqueda de valores sobre SQL existente

Se informa una evaluación offline sin llamadas al modelo. Las conexiones de ejecución y búsqueda son de solo lectura.

| Run | Identificador | Raíz validada | SHA-256 tables.json |
| --- | --- | --- | --- |
| ag | 20261202-175141_A-min_train_s2026 | ../datos_externos/sparc_ampliado/n100 | d063ea1bc78323958d50f869a46dea03988d0c7a4f8534c463dc430335127056 |
| base | 20261203-234615_A-min-estado-col_train_s2026 | ../datos_externos/sparc_ampliado/n100 | d063ea1bc78323958d50f869a46dea03988d0c7a4f8534c463dc430335127056 |
| g_ag | 20261204-141158_A-min_train_s2026 | ../datos_externos/cosql_ampliado/n100 | 4a1272de56edcc910857a5c53a31b78c553986ab5226313f4f645d3dd4a66cd4 |
| g_e2 | 20261206-173146_A-min-estado-col_train_s2026 | ../datos_externos/cosql_ampliado/n100 | 4a1272de56edcc910857a5c53a31b78c553986ab5226313f4f645d3dd4a66cd4 |

## Sanidad previa

| Run | Turnos | EX idéntico | EX diferente | Acuerdo % | ≥99 % | Errores de gold |
| --- | --- | --- | --- | --- | --- | --- |
| ag | 780 | 780 | 0 | 100.0000 | true | 0 |
| base | 780 | 780 | 0 | 100.0000 | true | 0 |
| g_ag | 3087 | 3087 | 0 | 100.0000 | true | 0 |
| g_e2 | 3087 | 3087 | 0 | 100.0000 | true | 0 |

## Criterios preestablecidos

C1 y C2 se evalúan solo sobre la simulación del SQL final: C1 exige ΔEX t≥2 ≥0 y pérdidas≤ganancias sobre todos los turnos de cada ejecución; C2 exige límite inferior del IC de ΔEX t≥2 en g_e2 ≥0. El flujo se informa separadamente.

| Run | ΔEX final t ≥ 2 pp | Ganancias (todos) | Pérdidas (todos) | C1 por run |
| --- | --- | --- | --- | --- |
| ag | 0.0000 | 0 | 0 | true |
| base | 0.0000 | 0 | 0 | true |
| g_ag | 2.0576 | 62 | 1 | true |
| g_e2 | 1.9662 | 59 | 0 | true |

C1 conjunto: **true**. C2: **true**; límite inferior en g_e2: 1.2874 pp.

## Definiciones

- **baseline**: Se compara contra el EX reejecutado de cada SQL original, evitando atribuir diferencias de reevaluación al buscador. La comprobación de sanidad publica por separado su acuerdo con el EX almacenado.
- Bootstrap: 10000 remuestras, semilla 2026, nivel 0.95, unidad diálogo; diferencia de proporciones agregadas de turnos.
- **criteria**: C1 y C2 se evalúan solo sobre la simulación del SQL final: C1 exige ΔEX t≥2 ≥0 y pérdidas≤ganancias sobre todos los turnos de cada ejecución; C2 exige límite inferior del IC de ΔEX t≥2 en g_e2 ≥0. El flujo se informa separadamente.
- **flow**: Se visita escalated.first cuando existe, después first y después correction.attempt cuando existe. Se aplica ValueFixer antes de ejecutar cada paso. Se reutilizan dentro de un turno resultados idénticos ya calculados; no hay caché persistente de SQL o EX.
- **flow_selection**: En la corrección se reutiliza choose_final, con el análisis de SqlElementExtractor para SQL modificado. Una discrepancia entre la ejecución actual de un paso sin modificar y su estado almacenado usa también el resultado final reparado y se cuenta aparte.
- **flow_stop**: Una salida reparada con filas detiene el flujo en ese paso. En escalated.first evita el escalado y también la corrección posterior si estaba registrada; en first evita la corrección pendiente. Esos contadores pueden solaparse. Un paso modificado que sigue fallando o vacío se marca no simulable y usa el SQL final reparado, incluso en la corrección terminal, siguiendo la regla conservadora del handoff.
- **implementation_difference**: La segunda simulación sigue la intervención antes de cada paso solicitada en el handoff. En el código actual de fewshot/configs.py, la búsqueda de valores de la corrección se aplica después de que se eligió la corrección (reason=corrected). Por ello no se presenta esta simulación como una reproducción literal de ese detalle de la configuración actual.
- **replacement_type**: Un literal es case_only si antes.lower()==después.lower(); diferencias de espacios son other. Un turno es case_only solo si todas sus sustituciones son de ese tipo; los mixtos pertenecen a other. Ganancias/pérdidas son cambios de EX, no meros cambios de categoría.
- **scoring**: Se usa OfficialMetrics(root).score_turn(...).ex, como el arnés, incluida su sustitución textual de value por 1. La ejecución para vacíos/errores usa el SQL original mediante execute en modo solo lectura. No se usa score_ex como sustituto.
- **statuses**: Se cuentan los registros devueltos por ValueFixer: exact, replaced, ambiguous, no_match y no_table por literal candidato. unparseable es un registro centinela por SQL o fallo de búsqueda y no representa un literal. Las fechas omitidas por el fixer no generan registro.
- **timing**: Los tiempos físicos no son deterministas. valores.json incorpora la primera medición real conservada en tiempos_C.json para la huella de código/entradas. Las ejecuciones posteriores recalculan todo el SQL y EX y reutilizan únicamente esa medición de referencia para permitir comparación byte a byte. La verificación conserva además los tiempos medidos en cada repetición.
- **value_error**: Se importa value_error sin modificarlo y se aplica a registros reconstruidos con SQL, ejecución y EX antes/después. Por definición de la función, el turno inicial no pertenece a esa categoría.

## Simulación sobre SQL final

### t ≥ 2

| Run | n | EX antes % | EX después % | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior | Error de valor antes / después | Vacíos antes / después | Errores ejecución antes / después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 555 | 64.3243 | 64.3243 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 2 / 2 | 38 / 37 | 10 / 10 |
| base | 555 | 65.9459 | 65.9459 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 3 / 3 | 33 / 32 | 4 / 4 |
| g_ag | 2187 | 63.9232 | 65.9808 | 46 | 1 | 2.0576 | 1.3538 | 2.8122 | 53 / 36 | 231 / 182 | 12 / 12 |
| g_e2 | 2187 | 65.0663 | 67.0325 | 43 | 0 | 1.9662 | 1.2874 | 2.6942 | 50 / 30 | 199 / 160 | 8 / 8 |

### turno 1

| Run | n | EX antes % | EX después % | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior | Error de valor antes / después | Vacíos antes / después | Errores ejecución antes / después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 225 | 79.5556 | 79.5556 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 / 0 | 9 / 9 | 1 / 1 |
| base | 225 | 79.5556 | 79.5556 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 / 0 | 9 / 9 | 1 / 1 |
| g_ag | 900 | 73.8889 | 75.6667 | 16 | 0 | 1.7778 | 0.8889 | 2.6667 | 0 / 0 | 63 / 49 | 7 / 7 |
| g_e2 | 900 | 73.8889 | 75.6667 | 16 | 0 | 1.7778 | 0.8889 | 2.6667 | 0 / 0 | 63 / 49 | 7 / 7 |

### todos

| Run | n | EX antes % | EX después % | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior | Error de valor antes / después | Vacíos antes / después | Errores ejecución antes / después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 780 | 68.7179 | 68.7179 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 2 / 2 | 47 / 46 | 11 / 11 |
| base | 780 | 69.8718 | 69.8718 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 3 / 3 | 42 / 41 | 5 / 5 |
| g_ag | 3087 | 66.8286 | 68.8047 | 62 | 1 | 1.9760 | 1.3531 | 2.6452 | 53 / 36 | 294 / 231 | 19 / 19 |
| g_e2 | 3087 | 67.6385 | 69.5497 | 59 | 0 | 1.9112 | 1.3003 | 2.5454 | 50 / 30 | 262 / 209 | 15 / 15 |

## Estados del buscador y sustituciones

Se cuentan los registros devueltos por ValueFixer: exact, replaced, ambiguous, no_match y no_table por literal candidato. unparseable es un registro centinela por SQL o fallo de búsqueda y no representa un literal. Las fechas omitidas por el fixer no generan registro.

| Run | exact | replaced | ambiguous | no_match | no_table | unparseable | Turnos con sustitución | % de turnos | Literales: solo caso | Literales: otros |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 276 | 1 | 0 | 25 | 0 | 0 | 1 | 0.1282 | 1 | 0 |
| base | 284 | 1 | 0 | 19 | 1 | 0 | 1 | 0.1282 | 1 | 0 |
| g_ag | 917 | 94 | 0 | 214 | 2 | 0 | 88 | 2.8507 | 89 | 5 |
| g_e2 | 936 | 87 | 0 | 194 | 3 | 0 | 83 | 2.6887 | 82 | 5 |

### Sustituciones: ag

| Estrato | Tipo de turno | Turnos | Ganancias | Pérdidas | Sin cambio EX |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | all_replaced | 1 | 0 | 0 | 1 |
| t ≥ 2 | case_only | 1 | 0 | 0 | 1 |
| t ≥ 2 | other | 0 | 0 | 0 | 0 |
| turno 1 | all_replaced | 0 | 0 | 0 | 0 |
| turno 1 | case_only | 0 | 0 | 0 | 0 |
| turno 1 | other | 0 | 0 | 0 | 0 |
| todos | all_replaced | 1 | 0 | 0 | 1 |
| todos | case_only | 1 | 0 | 0 | 1 |
| todos | other | 0 | 0 | 0 | 0 |
| turno 2 | all_replaced | 0 | 0 | 0 | 0 |
| turno 2 | case_only | 0 | 0 | 0 | 0 |
| turno 2 | other | 0 | 0 | 0 | 0 |
| turno 3 | all_replaced | 1 | 0 | 0 | 1 |
| turno 3 | case_only | 1 | 0 | 0 | 1 |
| turno 3 | other | 0 | 0 | 0 | 0 |
| t ≥ 4 | all_replaced | 0 | 0 | 0 | 0 |
| t ≥ 4 | case_only | 0 | 0 | 0 | 0 |
| t ≥ 4 | other | 0 | 0 | 0 | 0 |

### Sustituciones: base

| Estrato | Tipo de turno | Turnos | Ganancias | Pérdidas | Sin cambio EX |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | all_replaced | 1 | 0 | 0 | 1 |
| t ≥ 2 | case_only | 1 | 0 | 0 | 1 |
| t ≥ 2 | other | 0 | 0 | 0 | 0 |
| turno 1 | all_replaced | 0 | 0 | 0 | 0 |
| turno 1 | case_only | 0 | 0 | 0 | 0 |
| turno 1 | other | 0 | 0 | 0 | 0 |
| todos | all_replaced | 1 | 0 | 0 | 1 |
| todos | case_only | 1 | 0 | 0 | 1 |
| todos | other | 0 | 0 | 0 | 0 |
| turno 2 | all_replaced | 0 | 0 | 0 | 0 |
| turno 2 | case_only | 0 | 0 | 0 | 0 |
| turno 2 | other | 0 | 0 | 0 | 0 |
| turno 3 | all_replaced | 1 | 0 | 0 | 1 |
| turno 3 | case_only | 1 | 0 | 0 | 1 |
| turno 3 | other | 0 | 0 | 0 | 0 |
| t ≥ 4 | all_replaced | 0 | 0 | 0 | 0 |
| t ≥ 4 | case_only | 0 | 0 | 0 | 0 |
| t ≥ 4 | other | 0 | 0 | 0 | 0 |

### Sustituciones: g_ag

| Estrato | Tipo de turno | Turnos | Ganancias | Pérdidas | Sin cambio EX |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | all_replaced | 69 | 46 | 1 | 22 |
| t ≥ 2 | case_only | 66 | 43 | 1 | 22 |
| t ≥ 2 | other | 3 | 3 | 0 | 0 |
| turno 1 | all_replaced | 19 | 16 | 0 | 3 |
| turno 1 | case_only | 17 | 14 | 0 | 3 |
| turno 1 | other | 2 | 2 | 0 | 0 |
| todos | all_replaced | 88 | 62 | 1 | 25 |
| todos | case_only | 83 | 57 | 1 | 25 |
| todos | other | 5 | 5 | 0 | 0 |
| turno 2 | all_replaced | 26 | 21 | 0 | 5 |
| turno 2 | case_only | 24 | 19 | 0 | 5 |
| turno 2 | other | 2 | 2 | 0 | 0 |
| turno 3 | all_replaced | 25 | 16 | 0 | 9 |
| turno 3 | case_only | 24 | 15 | 0 | 9 |
| turno 3 | other | 1 | 1 | 0 | 0 |
| t ≥ 4 | all_replaced | 18 | 9 | 1 | 8 |
| t ≥ 4 | case_only | 18 | 9 | 1 | 8 |
| t ≥ 4 | other | 0 | 0 | 0 | 0 |

### Sustituciones: g_e2

| Estrato | Tipo de turno | Turnos | Ganancias | Pérdidas | Sin cambio EX |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | all_replaced | 64 | 43 | 0 | 21 |
| t ≥ 2 | case_only | 61 | 40 | 0 | 21 |
| t ≥ 2 | other | 3 | 3 | 0 | 0 |
| turno 1 | all_replaced | 19 | 16 | 0 | 3 |
| turno 1 | case_only | 17 | 14 | 0 | 3 |
| turno 1 | other | 2 | 2 | 0 | 0 |
| todos | all_replaced | 83 | 59 | 0 | 24 |
| todos | case_only | 78 | 54 | 0 | 24 |
| todos | other | 5 | 5 | 0 | 0 |
| turno 2 | all_replaced | 26 | 20 | 0 | 6 |
| turno 2 | case_only | 24 | 18 | 0 | 6 |
| turno 2 | other | 2 | 2 | 0 | 0 |
| turno 3 | all_replaced | 22 | 14 | 0 | 8 |
| turno 3 | case_only | 21 | 13 | 0 | 8 |
| turno 3 | other | 1 | 1 | 0 | 0 |
| t ≥ 4 | all_replaced | 16 | 9 | 0 | 7 |
| t ≥ 4 | case_only | 16 | 9 | 0 | 7 |
| t ≥ 4 | other | 0 | 0 | 0 | 0 |

## Simulación dentro del flujo

### t ≥ 2

| Run | n | EX antes % | EX después % | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior | Error de valor antes / después | Vacíos antes / después | Errores ejecución antes / después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 555 | 64.3243 | 64.3243 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 2 / 2 | 38 / 37 | 10 / 10 |
| base | 555 | 65.9459 | 66.1261 | 1 | 0 | 0.1802 | 0.0000 | 0.5505 | 3 / 3 | 33 / 32 | 4 / 4 |
| g_ag | 2187 | 63.9232 | 65.9351 | 46 | 2 | 2.0119 | 1.2981 | 2.7702 | 53 / 36 | 231 / 182 | 12 / 12 |
| g_e2 | 2187 | 65.0663 | 67.1696 | 47 | 1 | 2.1033 | 1.3928 | 2.8664 | 50 / 30 | 199 / 159 | 8 / 8 |

| Run | Escalados evitados | Correcciones evitadas | No simulables / fallback |
| --- | --- | --- | --- |
| ag | 0 | 1 | 0 |
| base | 1 | 1 | 0 |
| g_ag | 0 | 49 | 1 |
| g_e2 | 40 | 40 | 7 |

| Camino | ag | base | g_ag | g_e2 |
| --- | --- | --- | --- | --- |
| unchanged | 554 | 554 | 2116 | 2112 |
| first_fixed | 0 | 0 | 20 | 25 |
| correction_fixed | 0 | 0 | 1 | 0 |
| correction_rejected | 0 | 0 | 0 | 0 |
| avoided_escalation | 0 | 1 | 0 | 40 |
| avoided_correction | 1 | 0 | 49 | 3 |
| not_simulable_escalated | 0 | 0 | 0 | 6 |
| not_simulable_first | 0 | 0 | 0 | 0 |
| not_simulable_correction | 0 | 0 | 1 | 1 |
| trace_mismatch_fallback | 0 | 0 | 0 | 0 |

### turno 1

| Run | n | EX antes % | EX después % | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior | Error de valor antes / después | Vacíos antes / después | Errores ejecución antes / después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 225 | 79.5556 | 79.5556 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 / 0 | 9 / 9 | 1 / 1 |
| base | 225 | 79.5556 | 79.5556 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 / 0 | 9 / 9 | 1 / 1 |
| g_ag | 900 | 73.8889 | 75.6667 | 16 | 0 | 1.7778 | 0.8889 | 2.6667 | 0 / 0 | 63 / 49 | 7 / 7 |
| g_e2 | 900 | 73.8889 | 75.6667 | 16 | 0 | 1.7778 | 0.8889 | 2.6667 | 0 / 0 | 63 / 49 | 7 / 7 |

| Run | Escalados evitados | Correcciones evitadas | No simulables / fallback |
| --- | --- | --- | --- |
| ag | 0 | 0 | 0 |
| base | 0 | 0 | 0 |
| g_ag | 0 | 14 | 0 |
| g_e2 | 14 | 14 | 0 |

| Camino | ag | base | g_ag | g_e2 |
| --- | --- | --- | --- | --- |
| unchanged | 225 | 225 | 881 | 881 |
| first_fixed | 0 | 0 | 5 | 5 |
| correction_fixed | 0 | 0 | 0 | 0 |
| correction_rejected | 0 | 0 | 0 | 0 |
| avoided_escalation | 0 | 0 | 0 | 14 |
| avoided_correction | 0 | 0 | 14 | 0 |
| not_simulable_escalated | 0 | 0 | 0 | 0 |
| not_simulable_first | 0 | 0 | 0 | 0 |
| not_simulable_correction | 0 | 0 | 0 | 0 |
| trace_mismatch_fallback | 0 | 0 | 0 | 0 |

### todos

| Run | n | EX antes % | EX después % | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior | Error de valor antes / después | Vacíos antes / después | Errores ejecución antes / después |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 780 | 68.7179 | 68.7179 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 2 / 2 | 47 / 46 | 11 / 11 |
| base | 780 | 69.8718 | 70.0000 | 1 | 0 | 0.1282 | 0.0000 | 0.3896 | 3 / 3 | 42 / 41 | 5 / 5 |
| g_ag | 3087 | 66.8286 | 68.7723 | 62 | 2 | 1.9436 | 1.3112 | 2.6152 | 53 / 36 | 294 / 231 | 19 / 19 |
| g_e2 | 3087 | 67.6385 | 69.6469 | 63 | 1 | 2.0084 | 1.3619 | 2.6905 | 50 / 30 | 262 / 208 | 15 / 15 |

| Run | Escalados evitados | Correcciones evitadas | No simulables / fallback |
| --- | --- | --- | --- |
| ag | 0 | 1 | 0 |
| base | 1 | 1 | 0 |
| g_ag | 0 | 63 | 1 |
| g_e2 | 54 | 54 | 7 |

| Camino | ag | base | g_ag | g_e2 |
| --- | --- | --- | --- | --- |
| unchanged | 779 | 779 | 2997 | 2993 |
| first_fixed | 0 | 0 | 25 | 30 |
| correction_fixed | 0 | 0 | 1 | 0 |
| correction_rejected | 0 | 0 | 0 | 0 |
| avoided_escalation | 0 | 1 | 0 | 54 |
| avoided_correction | 1 | 0 | 63 | 3 |
| not_simulable_escalated | 0 | 0 | 0 | 6 |
| not_simulable_first | 0 | 0 | 0 | 0 |
| not_simulable_correction | 0 | 0 | 1 | 1 |
| trace_mismatch_fallback | 0 | 0 | 0 | 0 |

## Tasas de errores de valor

| Simulación | Run | Estrato | % antes | % después |
| --- | --- | --- | --- | --- |
| final_sql_simulation | ag | t ≥ 2 | 0.3604 | 0.3604 |
| final_sql_simulation | ag | turno 1 | 0.0000 | 0.0000 |
| final_sql_simulation | ag | todos | 0.2564 | 0.2564 |
| final_sql_simulation | base | t ≥ 2 | 0.5405 | 0.5405 |
| final_sql_simulation | base | turno 1 | 0.0000 | 0.0000 |
| final_sql_simulation | base | todos | 0.3846 | 0.3846 |
| final_sql_simulation | g_ag | t ≥ 2 | 2.4234 | 1.6461 |
| final_sql_simulation | g_ag | turno 1 | 0.0000 | 0.0000 |
| final_sql_simulation | g_ag | todos | 1.7169 | 1.1662 |
| final_sql_simulation | g_e2 | t ≥ 2 | 2.2862 | 1.3717 |
| final_sql_simulation | g_e2 | turno 1 | 0.0000 | 0.0000 |
| final_sql_simulation | g_e2 | todos | 1.6197 | 0.9718 |
| flow_simulation | ag | t ≥ 2 | 0.3604 | 0.3604 |
| flow_simulation | ag | turno 1 | 0.0000 | 0.0000 |
| flow_simulation | ag | todos | 0.2564 | 0.2564 |
| flow_simulation | base | t ≥ 2 | 0.5405 | 0.5405 |
| flow_simulation | base | turno 1 | 0.0000 | 0.0000 |
| flow_simulation | base | todos | 0.3846 | 0.3846 |
| flow_simulation | g_ag | t ≥ 2 | 2.4234 | 1.6461 |
| flow_simulation | g_ag | turno 1 | 0.0000 | 0.0000 |
| flow_simulation | g_ag | todos | 1.7169 | 1.1662 |
| flow_simulation | g_e2 | t ≥ 2 | 2.2862 | 1.3717 |
| flow_simulation | g_e2 | turno 1 | 0.0000 | 0.0000 |
| flow_simulation | g_e2 | todos | 1.6197 | 0.9718 |

## Tiempo del buscador por turno

Primera medición real de ValueFixer.fix por turno del SQL final, con esquema ya preparado; excluye ejecución SQL y evaluación EX. Se conserva como referencia para este código y estas entradas. No se cachean resultados SQL ni puntuaciones entre ejecuciones.

Los tiempos físicos no son deterministas. valores.json incorpora la primera medición real conservada en tiempos_C.json para la huella de código/entradas. Las ejecuciones posteriores recalculan todo el SQL y EX y reutilizan únicamente esa medición de referencia para permitir comparación byte a byte. La verificación conserva además los tiempos medidos en cada repetición.

| Run | Estrato | Turnos | Mediana ms | p95 ms |
| --- | --- | --- | --- | --- |
| ag | t ≥ 2 | 555 | 0.2048 | 0.6147 |
| ag | turno 1 | 225 | 0.1316 | 0.5366 |
| ag | todos | 780 | 0.1847 | 0.5959 |
| base | t ≥ 2 | 555 | 0.2027 | 0.5949 |
| base | turno 1 | 225 | 0.1266 | 0.5291 |
| base | todos | 780 | 0.1890 | 0.5810 |
| g_ag | t ≥ 2 | 2187 | 0.2158 | 0.6562 |
| g_ag | turno 1 | 900 | 0.1698 | 0.6371 |
| g_ag | todos | 3087 | 0.2030 | 0.6506 |
| g_e2 | t ≥ 2 | 2187 | 0.2425 | 0.7659 |
| g_e2 | turno 1 | 900 | 0.1832 | 0.7195 |
| g_e2 | todos | 3087 | 0.2242 | 0.7505 |

## Ejemplos de SParC train

### ag: ganancias

| Diálogo | Turno | Pregunta | Literal antes → después |
| --- | --- | --- | --- |

No se registran casos de este tipo.

### ag: pérdidas

| Diálogo | Turno | Pregunta | Literal antes → después |
| --- | --- | --- | --- |

No se registran casos de este tipo.

### base: ganancias

| Diálogo | Turno | Pregunta | Literal antes → después |
| --- | --- | --- | --- |

No se registran casos de este tipo.

### base: pérdidas

| Diálogo | Turno | Pregunta | Literal antes → después |
| --- | --- | --- | --- |

No se registran casos de este tipo.

## Comprobaciones y límites

- all_eight_tuning_keys_aligned: true.
- cosql_aggregates_only: true.
- data_root_hashes_match: true.
- flow_paths_partition_turns: true.
- no_dev_access: true.
- Contradicciones con los datos: 0.
- En ambas simulaciones, los turnos posteriores mantienen el historial predicho de la ejecución original; no se generan respuestas nuevas ni se mide el efecto de un historial modificado.
- La simulación principal modifica el SQL final. El comportamiento antes de escalados y correcciones se describe solo mediante la segunda simulación y su fallback para turnos no simulables.
- La segunda simulación sigue la intervención antes de cada paso solicitada en el handoff. En el código actual de fewshot/configs.py, la búsqueda de valores de la corrección se aplica después de que se eligió la corrección (reason=corrected). Por ello no se presenta esta simulación como una reproducción literal de ese detalle de la configuración actual.
- Una salida reparada con filas detiene el flujo en ese paso. En escalated.first evita el escalado y también la corrección posterior si estaba registrada; en first evita la corrección pendiente. Esos contadores pueden solaparse. Un paso modificado que sigue fallando o vacío se marca no simulable y usa el SQL final reparado, incluso en la corrección terminal, siguiendo la regla conservadora del handoff.
- Los tiempos físicos no son deterministas. valores.json incorpora la primera medición real conservada en tiempos_C.json para la huella de código/entradas. Las ejecuciones posteriores recalculan todo el SQL y EX y reutilizan únicamente esa medición de referencia para permitir comparación byte a byte. La verificación conserva además los tiempos medidos en cada repetición.
- Los agregados de CoSQL no incluyen preguntas, SQL, valores de base ni filas por turno. Los ejemplos se restringen a SParC train y al máximo indicado por tabla.
