# Análisis E — arreglos offline

## Sanidad

| Run | Turnos | EX coincidente | Acuerdo % | ≥99 % |
| --- | --- | --- | --- | --- |
| ag | 780 | 780 | 100.0000 | true |
| base | 780 | 780 | 100.0000 | true |
| g_ag | 3087 | 3087 | 100.0000 | true |
| g_e2 | 3087 | 3087 | 100.0000 | true |

## Definiciones fijadas

- **R0**: Comportamiento almacenado de escalado/corrección, encima de V0. En final_sql equivale a V0 final; en flow equivale a V0 reproducido.
- **R1**: Encima de V0, un primer SQL restringido aún vacío se conserva sin escalado. No cambia los escalados causados por error.
- **R2**: Encima de V0, se escala ante el restringido vacío; se conserva el restringido si el resultado final del escalado, incluida su corrección, falla o sigue vacío. Se retienen las llamadas ya realizadas. Interpretación confirmada por la autora.
- **R3**: Encima de V0, ante el restringido vacío solo se escala si WHERE contiene un literal de texto inspeccionado por V0 con estado no_match, ambiguous o no_table. Los literales numéricos, LIKE y operadores no inspeccionados por V0 no activan la condición.
- **V0**: ValueFixer importado sin cambios.
- **V1**: V0; solo ante no_match se acepta un único valor que contiene el literal o está contenido en él, eliminando espacios en blanco y usando lower(). No se sustituyen cadenas normalizadas vacías ni coincidencias múltiples.
- **V2**: V0; solo ante no_match, máximo difflib.SequenceMatcher(None, literal, valor).ratio() ≥0.85 sobre cadenas originales; se exige ganador único. Se cuentan todos los valores DISTINCT, incluido NULL; si exceden 5000 se omite la búsqueda difusa. Solo son candidatos los valores de texto.
- **V3**: Se intenta V1 y, si sigue sin coincidencia, V2. Una ambigüedad de V0 o V1 no se desempata mediante V2.
- **V4**: V3 y el mismo procedimiento para LIKE: se conserva la secuencia de % iniciales y finales y se busca el texto interior. Se omiten patrones con % interiores, _, ESCAPE, interior vacío, fechas o valores nuevos que introducirían comodines. Las omisiones se cuentan.
- **bootstrap**: PairedBootstrap importado, 10000 remuestras pareadas por diálogo, seed=2026, percentiles al 95%; diálogos ordenados. Se memoizan intervalos idénticos dentro de una ejecución.
- **costs**: Suma y media por turno de llamadas y input_tokens del prefijo retenido de output.llm_calls, sin reintentos. Se exige correspondencia exacta con las etapas. En casos no simulables se conserva la traza completa como estimación conservadora, no como medición de llamadas nuevas.
- **extra_wins_losses**: Cambios pareados de EX frente a V0: antes incorrecto/después correcto y viceversa; no son restas de los conteos frente al run.
- **final_sql**: V0–V4 reparan únicamente la salida final almacenada. R0–R3 parten de esa salida con V0 y consultan el restringido reparado para decidir si conservarlo; las etapas intermedias no se interrumpen por V0 en este modo. R1/R3 que conservan el restringido retienen solo su llamada.
- **flow**: Se reutiliza simulate_flow de C: restricted escalated.first, first y correction.attempt, con reparaciones antes de ejecutar. SQL cambiado que sigue fallando/vacío usa el SQL final reparado como sustitución conservadora. R1/R3 pueden terminar con un restringido vacío sin depender de llamadas futuras; R2 no interpreta como observado un resultado de flujo marcado no simulable.
- **lookup_events**: Contadores de decisiones por SQL único, base y variante en la caché; no representan turnos ni literales únicos globales.
- **trust**: Se informa por simulación. Ganancias/pérdidas de todos los turnos; ΔEX e IC de t≥2. V1–V4 se comparan de forma pareada con V0 del mismo modo; V0 y R0–R3 con el run almacenado. High tiene prioridad sobre Medium. También se imprimen los componentes booleanos.

## Confianza — final_sql

| Arreglo | Referencia | Sin pérdidas en todos | IC g_e2 inferior >0 | Pérdidas≤¼ ganancias en todos | Δ≥0 en todos | High | Medium | Low | Nivel |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | against_stored | false | true | true | true | false | true | false | Medium |
| V1 | against_V0 | false | true | true | true | false | true | false | Medium |
| V2 | against_V0 | false | true | true | true | false | true | false | Medium |
| V3 | against_V0 | false | true | true | true | false | true | false | Medium |
| V4 | against_V0 | false | true | true | true | false | true | false | Medium |
| R0 | against_stored | false | true | true | true | false | true | false | Medium |
| R1 | against_stored | false | false | false | false | false | false | true | Low |
| R2 | against_stored | false | true | true | true | false | true | false | Medium |
| R3 | against_stored | false | true | false | false | false | false | true | Low |

| Arreglo | Run | Ganancias | Pérdidas | Sin pérdidas | Pérdidas≤¼ ganancias | Δ t≥2 pp | Δ≥0 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 0 | 0 | true | true | 0.0000 | true |
| V0 | base | 0 | 0 | true | true | 0.0000 | true |
| V0 | g_ag | 62 | 1 | false | true | 2.0576 | true |
| V0 | g_e2 | 59 | 0 | true | true | 1.9662 | true |
| V1 | ag | 2 | 0 | true | true | 0.3604 | true |
| V1 | base | 2 | 0 | true | true | 0.3604 | true |
| V1 | g_ag | 55 | 3 | false | true | 1.9204 | true |
| V1 | g_e2 | 53 | 4 | false | true | 1.7833 | true |
| V2 | ag | 0 | 0 | true | true | 0.0000 | true |
| V2 | base | 0 | 0 | true | true | 0.0000 | true |
| V2 | g_ag | 18 | 1 | false | true | 0.6859 | true |
| V2 | g_e2 | 16 | 1 | false | true | 0.5944 | true |
| V3 | ag | 2 | 0 | true | true | 0.3604 | true |
| V3 | base | 2 | 0 | true | true | 0.3604 | true |
| V3 | g_ag | 66 | 4 | false | true | 2.3320 | true |
| V3 | g_e2 | 62 | 5 | false | true | 2.1033 | true |
| V4 | ag | 2 | 0 | true | true | 0.3604 | true |
| V4 | base | 2 | 0 | true | true | 0.3604 | true |
| V4 | g_ag | 66 | 4 | false | true | 2.3320 | true |
| V4 | g_e2 | 62 | 5 | false | true | 2.1033 | true |
| R0 | ag | 0 | 0 | true | true | 0.0000 | true |
| R0 | base | 0 | 0 | true | true | 0.0000 | true |
| R0 | g_ag | 62 | 1 | false | true | 2.0576 | true |
| R0 | g_e2 | 59 | 0 | true | true | 1.9662 | true |
| R1 | ag | 0 | 0 | true | true | 0.0000 | true |
| R1 | base | 1 | 7 | false | false | -1.0811 | false |
| R1 | g_ag | 62 | 1 | false | true | 2.0576 | true |
| R1 | g_e2 | 58 | 28 | false | false | 0.6859 | true |
| R2 | ag | 0 | 0 | true | true | 0.0000 | true |
| R2 | base | 0 | 0 | true | true | 0.0000 | true |
| R2 | g_ag | 62 | 1 | false | true | 2.0576 | true |
| R2 | g_e2 | 59 | 0 | true | true | 1.9662 | true |
| R3 | ag | 0 | 0 | true | true | 0.0000 | true |
| R3 | base | 1 | 4 | false | false | -0.5405 | false |
| R3 | g_ag | 62 | 1 | false | true | 2.0576 | true |
| R3 | g_e2 | 60 | 16 | false | false | 1.2803 | true |

### final_sql: t ≥ 2 — contra run almacenado

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | base | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | g_ag | 2187 | 46 | 1 | 2140 | 69 | 2.0576 | 1.3538 | 2.8122 | 0 |
| V0 | g_e2 | 2187 | 43 | 0 | 2144 | 64 | 1.9662 | 1.2874 | 2.6942 | 0 |
| V1 | ag | 555 | 2 | 0 | 553 | 8 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V1 | base | 555 | 2 | 0 | 553 | 7 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V1 | g_ag | 2187 | 91 | 4 | 2092 | 127 | 3.9781 | 2.8886 | 5.0979 | 0 |
| V1 | g_e2 | 2187 | 86 | 4 | 2097 | 120 | 3.7494 | 2.6891 | 4.8658 | 0 |
| V2 | ag | 555 | 0 | 0 | 555 | 6 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 555 | 0 | 0 | 555 | 4 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 2187 | 61 | 1 | 2125 | 85 | 2.7435 | 1.9564 | 3.5698 | 0 |
| V2 | g_e2 | 2187 | 56 | 0 | 2131 | 79 | 2.5606 | 1.8047 | 3.3548 | 0 |
| V3 | ag | 555 | 2 | 0 | 553 | 9 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V3 | base | 555 | 2 | 0 | 553 | 7 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V3 | g_ag | 2187 | 100 | 4 | 2083 | 137 | 4.3896 | 3.2704 | 5.5607 | 0 |
| V3 | g_e2 | 2187 | 93 | 4 | 2090 | 129 | 4.0695 | 2.9877 | 5.2215 | 0 |
| V4 | ag | 555 | 2 | 0 | 553 | 10 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V4 | base | 555 | 2 | 0 | 553 | 8 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V4 | g_ag | 2187 | 100 | 4 | 2083 | 142 | 4.3896 | 3.2704 | 5.5607 | 0 |
| V4 | g_e2 | 2187 | 93 | 4 | 2090 | 134 | 4.0695 | 2.9877 | 5.2215 | 0 |
| R0 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | base | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | g_ag | 2187 | 46 | 1 | 2140 | 69 | 2.0576 | 1.3538 | 2.8122 | 0 |
| R0 | g_e2 | 2187 | 43 | 0 | 2144 | 64 | 1.9662 | 1.2874 | 2.6942 | 0 |
| R1 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 555 | 1 | 7 | 547 | 24 | -1.0811 | -2.1544 | -0.1789 | 0 |
| R1 | g_ag | 2187 | 46 | 1 | 2140 | 69 | 2.0576 | 1.3538 | 2.8122 | 0 |
| R1 | g_e2 | 2187 | 42 | 27 | 2118 | 182 | 0.6859 | -0.1384 | 1.5471 | 0 |
| R2 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 555 | 0 | 0 | 555 | 15 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 2187 | 46 | 1 | 2140 | 69 | 2.0576 | 1.3538 | 2.8122 | 0 |
| R2 | g_e2 | 2187 | 43 | 0 | 2144 | 137 | 1.9662 | 1.2874 | 2.6942 | 0 |
| R3 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 555 | 1 | 4 | 550 | 16 | -0.5405 | -1.4134 | 0.1802 | 0 |
| R3 | g_ag | 2187 | 46 | 1 | 2140 | 69 | 2.0576 | 1.3538 | 2.8122 | 0 |
| R3 | g_e2 | 2187 | 44 | 16 | 2127 | 116 | 1.2803 | 0.4998 | 2.0862 | 0 |

### final_sql: t ≥ 2 — incrementos frente a V0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | ag | 555 | 2 | 0 | 553 | 7 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V1 | base | 555 | 2 | 0 | 553 | 6 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V1 | g_ag | 2187 | 45 | 3 | 2139 | 59 | 1.9204 | 1.1210 | 2.7920 | 0 |
| V1 | g_e2 | 2187 | 43 | 4 | 2140 | 57 | 1.7833 | 0.9991 | 2.6517 | 0 |
| V2 | ag | 555 | 0 | 0 | 555 | 5 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 555 | 0 | 0 | 555 | 3 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 2187 | 15 | 0 | 2172 | 16 | 0.6859 | 0.3591 | 1.0834 | 0 |
| V2 | g_e2 | 2187 | 13 | 0 | 2174 | 15 | 0.5944 | 0.2746 | 0.9682 | 0 |
| V3 | ag | 555 | 2 | 0 | 553 | 8 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V3 | base | 555 | 2 | 0 | 553 | 6 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V3 | g_ag | 2187 | 54 | 3 | 2130 | 69 | 2.3320 | 1.4808 | 3.2374 | 0 |
| V3 | g_e2 | 2187 | 50 | 4 | 2133 | 66 | 2.1033 | 1.2700 | 3.0082 | 0 |
| V4 | ag | 555 | 2 | 0 | 553 | 9 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V4 | base | 555 | 2 | 0 | 553 | 7 | 0.3604 | 0.0000 | 1.1009 | 0 |
| V4 | g_ag | 2187 | 54 | 3 | 2130 | 74 | 2.3320 | 1.4808 | 3.2374 | 0 |
| V4 | g_e2 | 2187 | 50 | 4 | 2133 | 71 | 2.1033 | 1.2700 | 3.0082 | 0 |

### final_sql: t ≥ 2 — incrementos frente a R0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | ag | 555 | 0 | 0 | 555 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 555 | 1 | 7 | 547 | 23 | -1.0811 | -2.1544 | -0.1789 | 0 |
| R1 | g_ag | 2187 | 0 | 0 | 2187 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_e2 | 2187 | 1 | 29 | 2157 | 120 | -1.2803 | -1.7907 | -0.8167 | 0 |
| R2 | ag | 555 | 0 | 0 | 555 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 555 | 0 | 0 | 555 | 14 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 2187 | 0 | 0 | 2187 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_e2 | 2187 | 0 | 0 | 2187 | 73 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | ag | 555 | 0 | 0 | 555 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 555 | 1 | 4 | 550 | 15 | -0.5405 | -1.4134 | 0.1802 | 0 |
| R3 | g_ag | 2187 | 0 | 0 | 2187 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_e2 | 2187 | 1 | 16 | 2170 | 52 | -0.6859 | -1.0758 | -0.3223 | 0 |

### final_sql: t ≥ 2 — costes retenidos de la traza

| Arreglo | Run | Llamadas/turno originales | Llamadas/turno retenidas | Llamadas evitadas | Tokens/turno originales | Tokens/turno retenidos | Turnos con traza conservadora |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R0 | ag | 1.1063 | 1.1063 | 0 | 8778.6306 | 8778.6306 | 0 |
| R0 | base | 1.1640 | 1.1640 | 0 | 1999.2649 | 1999.2649 | 0 |
| R0 | g_ag | 1.1335 | 1.1335 | 0 | 8991.8514 | 8991.8514 | 0 |
| R0 | g_e2 | 1.2254 | 1.2254 | 0 | 2539.0082 | 2539.0082 | 0 |
| R1 | ag | 1.1063 | 1.1063 | 0 | 8778.6306 | 8778.6306 | 0 |
| R1 | base | 1.1640 | 1.0252 | 77 | 1999.2649 | 891.2613 | 0 |
| R1 | g_ag | 1.1335 | 1.1335 | 0 | 8991.8514 | 8991.8514 | 0 |
| R1 | g_e2 | 1.2254 | 1.0576 | 367 | 2539.0082 | 1203.4476 | 0 |
| R2 | ag | 1.1063 | 1.1063 | 0 | 8778.6306 | 8778.6306 | 0 |
| R2 | base | 1.1640 | 1.1640 | 0 | 1999.2649 | 1999.2649 | 0 |
| R2 | g_ag | 1.1335 | 1.1335 | 0 | 8991.8514 | 8991.8514 | 0 |
| R2 | g_e2 | 1.2254 | 1.2254 | 0 | 2539.0082 | 2539.0082 | 0 |
| R3 | ag | 1.1063 | 1.1063 | 0 | 8778.6306 | 8778.6306 | 0 |
| R3 | base | 1.1640 | 1.0775 | 48 | 1999.2649 | 1307.3802 | 0 |
| R3 | g_ag | 1.1335 | 1.1335 | 0 | 8991.8514 | 8991.8514 | 0 |
| R3 | g_e2 | 1.2254 | 1.1637 | 135 | 2539.0082 | 2050.1166 | 0 |

### final_sql: turno 1 — contra run almacenado

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| V0 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| V1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | g_ag | 900 | 26 | 0 | 874 | 32 | 2.8889 | 1.8889 | 4.0000 | 0 |
| V1 | g_e2 | 900 | 26 | 0 | 874 | 32 | 2.8889 | 1.8889 | 4.0000 | 0 |
| V2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 900 | 19 | 1 | 880 | 24 | 2.0000 | 1.1111 | 3.0000 | 0 |
| V2 | g_e2 | 900 | 19 | 1 | 880 | 24 | 2.0000 | 1.1111 | 3.0000 | 0 |
| V3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | g_ag | 900 | 28 | 1 | 871 | 35 | 3.0000 | 1.8889 | 4.2222 | 0 |
| V3 | g_e2 | 900 | 28 | 1 | 871 | 35 | 3.0000 | 1.8889 | 4.2222 | 0 |
| V4 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | g_ag | 900 | 28 | 1 | 871 | 39 | 3.0000 | 1.8889 | 4.2222 | 0 |
| V4 | g_e2 | 900 | 28 | 1 | 871 | 39 | 3.0000 | 1.8889 | 4.2222 | 0 |
| R0 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R0 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R1 | g_e2 | 900 | 16 | 1 | 883 | 21 | 1.6667 | 0.7778 | 2.5556 | 0 |
| R2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R2 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R3 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |

### final_sql: turno 1 — incrementos frente a V0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | g_ag | 900 | 10 | 0 | 890 | 13 | 1.1111 | 0.4444 | 1.7778 | 0 |
| V1 | g_e2 | 900 | 10 | 0 | 890 | 13 | 1.1111 | 0.4444 | 1.7778 | 0 |
| V2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 900 | 3 | 1 | 896 | 5 | 0.2222 | -0.2222 | 0.6667 | 0 |
| V2 | g_e2 | 900 | 3 | 1 | 896 | 5 | 0.2222 | -0.2222 | 0.6667 | 0 |
| V3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | g_ag | 900 | 12 | 1 | 887 | 16 | 1.2222 | 0.4444 | 2.0000 | 0 |
| V3 | g_e2 | 900 | 12 | 1 | 887 | 16 | 1.2222 | 0.4444 | 2.0000 | 0 |
| V4 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | g_ag | 900 | 12 | 1 | 887 | 20 | 1.2222 | 0.4444 | 2.0000 | 0 |
| V4 | g_e2 | 900 | 12 | 1 | 887 | 20 | 1.2222 | 0.4444 | 2.0000 | 0 |

### final_sql: turno 1 — incrementos frente a R0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_ag | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_e2 | 900 | 0 | 1 | 899 | 2 | -0.1111 | -0.3333 | 0.0000 | 0 |
| R2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_e2 | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_ag | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_e2 | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |

### final_sql: turno 1 — costes retenidos de la traza

| Arreglo | Run | Llamadas/turno originales | Llamadas/turno retenidas | Llamadas evitadas | Tokens/turno originales | Tokens/turno retenidos | Turnos con traza conservadora |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R0 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R0 | base | 1.1867 | 1.1867 | 0 | 9354.3600 | 9354.3600 | 0 |
| R0 | g_ag | 1.0956 | 1.0956 | 0 | 8622.2567 | 8622.2567 | 0 |
| R0 | g_e2 | 1.1911 | 1.1911 | 0 | 9364.8678 | 9364.8678 | 0 |
| R1 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R1 | base | 1.1867 | 1.1067 | 18 | 9354.3600 | 8698.9333 | 0 |
| R1 | g_ag | 1.0956 | 1.0956 | 0 | 8622.2567 | 8622.2567 | 0 |
| R1 | g_e2 | 1.1911 | 1.0778 | 102 | 9364.8678 | 8468.3189 | 0 |
| R2 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R2 | base | 1.1867 | 1.1867 | 0 | 9354.3600 | 9354.3600 | 0 |
| R2 | g_ag | 1.0956 | 1.0956 | 0 | 8622.2567 | 8622.2567 | 0 |
| R2 | g_e2 | 1.1911 | 1.1911 | 0 | 9364.8678 | 9364.8678 | 0 |
| R3 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R3 | base | 1.1867 | 1.1333 | 12 | 9354.3600 | 8918.5244 | 0 |
| R3 | g_ag | 1.0956 | 1.0956 | 0 | 8622.2567 | 8622.2567 | 0 |
| R3 | g_e2 | 1.1911 | 1.1489 | 38 | 9364.8678 | 9030.5011 | 0 |

### final_sql: todos — contra run almacenado

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | base | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | g_ag | 3087 | 62 | 1 | 3024 | 88 | 1.9760 | 1.3531 | 2.6452 | 0 |
| V0 | g_e2 | 3087 | 59 | 0 | 3028 | 83 | 1.9112 | 1.3003 | 2.5454 | 0 |
| V1 | ag | 780 | 2 | 0 | 778 | 8 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V1 | base | 780 | 2 | 0 | 778 | 7 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V1 | g_ag | 3087 | 117 | 4 | 2966 | 159 | 3.6605 | 2.7258 | 4.6278 | 0 |
| V1 | g_e2 | 3087 | 112 | 4 | 2971 | 152 | 3.4985 | 2.5666 | 4.4700 | 0 |
| V2 | ag | 780 | 0 | 0 | 780 | 6 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 780 | 0 | 0 | 780 | 4 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 3087 | 80 | 2 | 3005 | 109 | 2.5267 | 1.8211 | 3.2682 | 0 |
| V2 | g_e2 | 3087 | 75 | 1 | 3011 | 103 | 2.3971 | 1.7133 | 3.1230 | 0 |
| V3 | ag | 780 | 2 | 0 | 778 | 9 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V3 | base | 780 | 2 | 0 | 778 | 7 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V3 | g_ag | 3087 | 128 | 5 | 2954 | 172 | 3.9845 | 3.0085 | 4.9770 | 0 |
| V3 | g_e2 | 3087 | 121 | 5 | 2961 | 164 | 3.7577 | 2.7913 | 4.7588 | 0 |
| V4 | ag | 780 | 2 | 0 | 778 | 10 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V4 | base | 780 | 2 | 0 | 778 | 8 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V4 | g_ag | 3087 | 128 | 5 | 2954 | 181 | 3.9845 | 3.0085 | 4.9770 | 0 |
| V4 | g_e2 | 3087 | 121 | 5 | 2961 | 173 | 3.7577 | 2.7913 | 4.7588 | 0 |
| R0 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | base | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | g_ag | 3087 | 62 | 1 | 3024 | 88 | 1.9760 | 1.3531 | 2.6452 | 0 |
| R0 | g_e2 | 3087 | 59 | 0 | 3028 | 83 | 1.9112 | 1.3003 | 2.5454 | 0 |
| R1 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 780 | 1 | 7 | 772 | 24 | -0.7692 | -1.5345 | -0.1276 | 0 |
| R1 | g_ag | 3087 | 62 | 1 | 3024 | 88 | 1.9760 | 1.3531 | 2.6452 | 0 |
| R1 | g_e2 | 3087 | 58 | 28 | 3001 | 203 | 0.9718 | 0.2612 | 1.6971 | 0 |
| R2 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 780 | 0 | 0 | 780 | 15 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 3087 | 62 | 1 | 3024 | 88 | 1.9760 | 1.3531 | 2.6452 | 0 |
| R2 | g_e2 | 3087 | 59 | 0 | 3028 | 156 | 1.9112 | 1.3003 | 2.5454 | 0 |
| R3 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 780 | 1 | 4 | 775 | 16 | -0.3846 | -1.0114 | 0.1282 | 0 |
| R3 | g_ag | 3087 | 62 | 1 | 3024 | 88 | 1.9760 | 1.3531 | 2.6452 | 0 |
| R3 | g_e2 | 3087 | 60 | 16 | 3011 | 135 | 1.4253 | 0.7482 | 2.1188 | 0 |

### final_sql: todos — incrementos frente a V0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | ag | 780 | 2 | 0 | 778 | 7 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V1 | base | 780 | 2 | 0 | 778 | 6 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V1 | g_ag | 3087 | 55 | 3 | 3029 | 72 | 1.6845 | 1.0029 | 2.4201 | 0 |
| V1 | g_e2 | 3087 | 53 | 4 | 3030 | 70 | 1.5873 | 0.9144 | 2.3174 | 0 |
| V2 | ag | 780 | 0 | 0 | 780 | 5 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 780 | 0 | 0 | 780 | 3 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 3087 | 18 | 1 | 3068 | 21 | 0.5507 | 0.2586 | 0.8966 | 0 |
| V2 | g_e2 | 3087 | 16 | 1 | 3070 | 20 | 0.4859 | 0.1967 | 0.8154 | 0 |
| V3 | ag | 780 | 2 | 0 | 778 | 8 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V3 | base | 780 | 2 | 0 | 778 | 6 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V3 | g_ag | 3087 | 66 | 4 | 3017 | 85 | 2.0084 | 1.2903 | 2.7922 | 0 |
| V3 | g_e2 | 3087 | 62 | 5 | 3020 | 82 | 1.8465 | 1.1364 | 2.6215 | 0 |
| V4 | ag | 780 | 2 | 0 | 778 | 9 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V4 | base | 780 | 2 | 0 | 778 | 7 | 0.2564 | 0.0000 | 0.7792 | 0 |
| V4 | g_ag | 3087 | 66 | 4 | 3017 | 94 | 2.0084 | 1.2903 | 2.7922 | 0 |
| V4 | g_e2 | 3087 | 62 | 5 | 3020 | 91 | 1.8465 | 1.1364 | 2.6215 | 0 |

### final_sql: todos — incrementos frente a R0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | ag | 780 | 0 | 0 | 780 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 780 | 1 | 7 | 772 | 23 | -0.7692 | -1.5345 | -0.1276 | 0 |
| R1 | g_ag | 3087 | 0 | 0 | 3087 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_e2 | 3087 | 1 | 30 | 3056 | 122 | -0.9394 | -1.3025 | -0.6121 | 0 |
| R2 | ag | 780 | 0 | 0 | 780 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 780 | 0 | 0 | 780 | 14 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 3087 | 0 | 0 | 3087 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_e2 | 3087 | 0 | 0 | 3087 | 73 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | ag | 780 | 0 | 0 | 780 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 780 | 1 | 4 | 775 | 15 | -0.3846 | -1.0114 | 0.1282 | 0 |
| R3 | g_ag | 3087 | 0 | 0 | 3087 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_e2 | 3087 | 1 | 16 | 3070 | 52 | -0.4859 | -0.7651 | -0.2279 | 0 |

### final_sql: todos — costes retenidos de la traza

| Arreglo | Run | Llamadas/turno originales | Llamadas/turno retenidas | Llamadas evitadas | Tokens/turno originales | Tokens/turno retenidos | Turnos con traza conservadora |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R0 | ag | 1.1026 | 1.1026 | 0 | 8734.7487 | 8734.7487 | 0 |
| R0 | base | 1.1705 | 1.1705 | 0 | 4120.9269 | 4120.9269 | 0 |
| R0 | g_ag | 1.1224 | 1.1224 | 0 | 8884.0978 | 8884.0978 | 0 |
| R0 | g_e2 | 1.2154 | 1.2154 | 0 | 4529.0547 | 4529.0547 | 0 |
| R1 | ag | 1.1026 | 1.1026 | 0 | 8734.7487 | 8734.7487 | 0 |
| R1 | base | 1.1705 | 1.0487 | 95 | 4120.9269 | 3143.4744 | 0 |
| R1 | g_ag | 1.1224 | 1.1224 | 0 | 8884.0978 | 8884.0978 | 0 |
| R1 | g_e2 | 1.2154 | 1.0635 | 469 | 4529.0547 | 3321.4859 | 0 |
| R2 | ag | 1.1026 | 1.1026 | 0 | 8734.7487 | 8734.7487 | 0 |
| R2 | base | 1.1705 | 1.1705 | 0 | 4120.9269 | 4120.9269 | 0 |
| R2 | g_ag | 1.1224 | 1.1224 | 0 | 8884.0978 | 8884.0978 | 0 |
| R2 | g_e2 | 1.2154 | 1.2154 | 0 | 4529.0547 | 4529.0547 | 0 |
| R3 | ag | 1.1026 | 1.1026 | 0 | 8734.7487 | 8734.7487 | 0 |
| R3 | base | 1.1705 | 1.0936 | 60 | 4120.9269 | 3502.9026 | 0 |
| R3 | g_ag | 1.1224 | 1.1224 | 0 | 8884.0978 | 8884.0978 | 0 |
| R3 | g_e2 | 1.2154 | 1.1594 | 173 | 4529.0547 | 4085.2141 | 0 |

### Caminos — final_sql, todos los turnos

| Arreglo | Run | Camino | Turnos |
| --- | --- | --- | --- |
| V0 | ag | unchanged | 780 |
| V0 | base | unchanged | 780 |
| V0 | g_ag | unchanged | 3087 |
| V0 | g_e2 | unchanged | 3087 |
| V1 | ag | unchanged | 780 |
| V1 | base | unchanged | 780 |
| V1 | g_ag | unchanged | 3087 |
| V1 | g_e2 | unchanged | 3087 |
| V2 | ag | unchanged | 780 |
| V2 | base | unchanged | 780 |
| V2 | g_ag | unchanged | 3087 |
| V2 | g_e2 | unchanged | 3087 |
| V3 | ag | unchanged | 780 |
| V3 | base | unchanged | 780 |
| V3 | g_ag | unchanged | 3087 |
| V3 | g_e2 | unchanged | 3087 |
| V4 | ag | unchanged | 780 |
| V4 | base | unchanged | 780 |
| V4 | g_ag | unchanged | 3087 |
| V4 | g_e2 | unchanged | 3087 |
| R0 | ag | unchanged | 780 |
| R0 | base | unchanged | 780 |
| R0 | g_ag | unchanged | 3087 |
| R0 | g_e2 | unchanged | 3087 |
| R1 | ag | unchanged | 780 |
| R1 | base | R1_kept_restricted | 51 |
| R1 | base | unchanged | 729 |
| R1 | g_ag | unchanged | 3087 |
| R1 | g_e2 | R1_kept_restricted | 253 |
| R1 | g_e2 | unchanged | 2834 |
| R2 | ag | unchanged | 780 |
| R2 | base | R2_kept_restricted_after_full | 42 |
| R2 | base | unchanged | 738 |
| R2 | g_ag | unchanged | 3087 |
| R2 | g_e2 | R2_kept_restricted_after_full | 204 |
| R2 | g_e2 | unchanged | 2883 |
| R3 | ag | unchanged | 780 |
| R3 | base | R3_kept_restricted | 32 |
| R3 | base | unchanged | 748 |
| R3 | g_ag | unchanged | 3087 |
| R3 | g_e2 | R3_kept_restricted | 96 |
| R3 | g_e2 | unchanged | 2991 |

## Confianza — flow

| Arreglo | Referencia | Sin pérdidas en todos | IC g_e2 inferior >0 | Pérdidas≤¼ ganancias en todos | Δ≥0 en todos | High | Medium | Low | Nivel |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | against_stored | false | true | true | true | false | true | false | Medium |
| V1 | against_V0 | false | true | true | true | false | true | false | Medium |
| V2 | against_V0 | false | true | true | true | false | true | false | Medium |
| V3 | against_V0 | false | true | true | true | false | true | false | Medium |
| V4 | against_V0 | false | true | true | true | false | true | false | Medium |
| R0 | against_stored | false | true | true | true | false | true | false | Medium |
| R1 | against_stored | false | false | false | false | false | false | true | Low |
| R2 | against_stored | false | true | true | true | false | true | false | Medium |
| R3 | against_stored | false | true | false | false | false | false | true | Low |

| Arreglo | Run | Ganancias | Pérdidas | Sin pérdidas | Pérdidas≤¼ ganancias | Δ t≥2 pp | Δ≥0 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 0 | 0 | true | true | 0.0000 | true |
| V0 | base | 1 | 0 | true | true | 0.1802 | true |
| V0 | g_ag | 62 | 2 | false | true | 2.0119 | true |
| V0 | g_e2 | 63 | 1 | false | true | 2.1033 | true |
| V1 | ag | 2 | 0 | true | true | 0.3604 | true |
| V1 | base | 2 | 0 | true | true | 0.3604 | true |
| V1 | g_ag | 55 | 3 | false | true | 1.9204 | true |
| V1 | g_e2 | 52 | 5 | false | true | 1.6918 | true |
| V2 | ag | 0 | 0 | true | true | 0.0000 | true |
| V2 | base | 0 | 0 | true | true | 0.0000 | true |
| V2 | g_ag | 18 | 1 | false | true | 0.6859 | true |
| V2 | g_e2 | 16 | 1 | false | true | 0.5944 | true |
| V3 | ag | 2 | 0 | true | true | 0.3604 | true |
| V3 | base | 2 | 0 | true | true | 0.3604 | true |
| V3 | g_ag | 66 | 4 | false | true | 2.3320 | true |
| V3 | g_e2 | 61 | 6 | false | true | 2.0119 | true |
| V4 | ag | 2 | 0 | true | true | 0.3604 | true |
| V4 | base | 2 | 0 | true | true | 0.3604 | true |
| V4 | g_ag | 66 | 4 | false | true | 2.3320 | true |
| V4 | g_e2 | 61 | 6 | false | true | 2.0119 | true |
| R0 | ag | 0 | 0 | true | true | 0.0000 | true |
| R0 | base | 1 | 0 | true | true | 0.1802 | true |
| R0 | g_ag | 62 | 2 | false | true | 2.0119 | true |
| R0 | g_e2 | 63 | 1 | false | true | 2.1033 | true |
| R1 | ag | 0 | 0 | true | true | 0.0000 | true |
| R1 | base | 2 | 7 | false | false | -0.9009 | false |
| R1 | g_ag | 62 | 2 | false | true | 2.0119 | true |
| R1 | g_e2 | 62 | 29 | false | false | 0.8230 | true |
| R2 | ag | 0 | 0 | true | true | 0.0000 | true |
| R2 | base | 1 | 0 | true | true | 0.1802 | true |
| R2 | g_ag | 62 | 2 | false | true | 2.0119 | true |
| R2 | g_e2 | 63 | 1 | false | true | 2.1033 | true |
| R3 | ag | 0 | 0 | true | true | 0.0000 | true |
| R3 | base | 2 | 4 | false | false | -0.3604 | false |
| R3 | g_ag | 62 | 2 | false | true | 2.0119 | true |
| R3 | g_e2 | 64 | 17 | false | false | 1.4175 | true |

### flow: t ≥ 2 — contra run almacenado

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | base | 555 | 1 | 0 | 554 | 1 | 0.1802 | 0.0000 | 0.5505 | 0 |
| V0 | g_ag | 2187 | 46 | 2 | 2139 | 70 | 2.0119 | 1.2981 | 2.7702 | 1 |
| V0 | g_e2 | 2187 | 47 | 1 | 2139 | 67 | 2.1033 | 1.3928 | 2.8664 | 7 |
| V1 | ag | 555 | 2 | 0 | 553 | 8 | 0.3604 | 0.0000 | 1.1009 | 3 |
| V1 | base | 555 | 3 | 0 | 552 | 7 | 0.5405 | 0.0000 | 1.4545 | 2 |
| V1 | g_ag | 2187 | 91 | 5 | 2091 | 129 | 3.9323 | 2.8406 | 5.0552 | 7 |
| V1 | g_e2 | 2187 | 89 | 6 | 2092 | 125 | 3.7952 | 2.7273 | 4.9293 | 13 |
| V2 | ag | 555 | 0 | 0 | 555 | 6 | 0.0000 | 0.0000 | 0.0000 | 3 |
| V2 | base | 555 | 1 | 0 | 554 | 4 | 0.1802 | 0.0000 | 0.5505 | 2 |
| V2 | g_ag | 2187 | 61 | 2 | 2124 | 86 | 2.6978 | 1.9079 | 3.5333 | 1 |
| V2 | g_e2 | 2187 | 60 | 1 | 2126 | 83 | 2.6978 | 1.9160 | 3.5289 | 8 |
| V3 | ag | 555 | 2 | 0 | 553 | 9 | 0.3604 | 0.0000 | 1.1009 | 3 |
| V3 | base | 555 | 3 | 0 | 552 | 7 | 0.5405 | 0.0000 | 1.4545 | 2 |
| V3 | g_ag | 2187 | 100 | 5 | 2082 | 139 | 4.3438 | 3.2330 | 5.5133 | 7 |
| V3 | g_e2 | 2187 | 96 | 6 | 2085 | 134 | 4.1152 | 3.0178 | 5.2561 | 13 |
| V4 | ag | 555 | 2 | 0 | 553 | 10 | 0.3604 | 0.0000 | 1.1009 | 3 |
| V4 | base | 555 | 3 | 0 | 552 | 8 | 0.5405 | 0.0000 | 1.4545 | 2 |
| V4 | g_ag | 2187 | 100 | 5 | 2082 | 144 | 4.3438 | 3.2330 | 5.5133 | 7 |
| V4 | g_e2 | 2187 | 96 | 6 | 2085 | 139 | 4.1152 | 3.0178 | 5.2561 | 13 |
| R0 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | base | 555 | 1 | 0 | 554 | 1 | 0.1802 | 0.0000 | 0.5505 | 0 |
| R0 | g_ag | 2187 | 46 | 2 | 2139 | 70 | 2.0119 | 1.2981 | 2.7702 | 1 |
| R0 | g_e2 | 2187 | 47 | 1 | 2139 | 67 | 2.1033 | 1.3928 | 2.8664 | 7 |
| R1 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 555 | 2 | 7 | 546 | 24 | -0.9009 | -1.9928 | 0.0043 | 0 |
| R1 | g_ag | 2187 | 46 | 2 | 2139 | 70 | 2.0119 | 1.2981 | 2.7702 | 1 |
| R1 | g_e2 | 2187 | 46 | 28 | 2113 | 185 | 0.8230 | -0.0453 | 1.7071 | 2 |
| R2 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 555 | 1 | 0 | 554 | 15 | 0.1802 | 0.0000 | 0.5505 | 0 |
| R2 | g_ag | 2187 | 46 | 2 | 2139 | 70 | 2.0119 | 1.2981 | 2.7702 | 1 |
| R2 | g_e2 | 2187 | 47 | 1 | 2139 | 137 | 2.1033 | 1.3928 | 2.8664 | 7 |
| R3 | ag | 555 | 0 | 0 | 555 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 555 | 2 | 4 | 549 | 16 | -0.3604 | -1.2681 | 0.5300 | 0 |
| R3 | g_ag | 2187 | 46 | 2 | 2139 | 70 | 2.0119 | 1.2981 | 2.7702 | 1 |
| R3 | g_e2 | 2187 | 48 | 17 | 2122 | 119 | 1.4175 | 0.6013 | 2.2594 | 4 |

### flow: t ≥ 2 — incrementos frente a V0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | ag | 555 | 2 | 0 | 553 | 7 | 0.3604 | 0.0000 | 1.1009 | 3 |
| V1 | base | 555 | 2 | 0 | 553 | 6 | 0.3604 | 0.0000 | 1.1009 | 2 |
| V1 | g_ag | 2187 | 45 | 3 | 2139 | 60 | 1.9204 | 1.1210 | 2.7920 | 7 |
| V1 | g_e2 | 2187 | 42 | 5 | 2140 | 59 | 1.6918 | 0.9091 | 2.5515 | 13 |
| V2 | ag | 555 | 0 | 0 | 555 | 5 | 0.0000 | 0.0000 | 0.0000 | 3 |
| V2 | base | 555 | 0 | 0 | 555 | 3 | 0.0000 | 0.0000 | 0.0000 | 2 |
| V2 | g_ag | 2187 | 15 | 0 | 2172 | 16 | 0.6859 | 0.3591 | 1.0834 | 1 |
| V2 | g_e2 | 2187 | 13 | 0 | 2174 | 16 | 0.5944 | 0.2746 | 0.9682 | 8 |
| V3 | ag | 555 | 2 | 0 | 553 | 8 | 0.3604 | 0.0000 | 1.1009 | 3 |
| V3 | base | 555 | 2 | 0 | 553 | 6 | 0.3604 | 0.0000 | 1.1009 | 2 |
| V3 | g_ag | 2187 | 54 | 3 | 2130 | 70 | 2.3320 | 1.4808 | 3.2374 | 7 |
| V3 | g_e2 | 2187 | 49 | 5 | 2133 | 68 | 2.0119 | 1.1894 | 2.9158 | 13 |
| V4 | ag | 555 | 2 | 0 | 553 | 9 | 0.3604 | 0.0000 | 1.1009 | 3 |
| V4 | base | 555 | 2 | 0 | 553 | 7 | 0.3604 | 0.0000 | 1.1009 | 2 |
| V4 | g_ag | 2187 | 54 | 3 | 2130 | 75 | 2.3320 | 1.4808 | 3.2374 | 7 |
| V4 | g_e2 | 2187 | 49 | 5 | 2133 | 73 | 2.0119 | 1.1894 | 2.9158 | 13 |

### flow: t ≥ 2 — incrementos frente a R0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | ag | 555 | 0 | 0 | 555 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 555 | 1 | 7 | 547 | 23 | -1.0811 | -2.1544 | -0.1789 | 0 |
| R1 | g_ag | 2187 | 0 | 0 | 2187 | 0 | 0.0000 | 0.0000 | 0.0000 | 1 |
| R1 | g_e2 | 2187 | 1 | 29 | 2157 | 120 | -1.2803 | -1.7907 | -0.8167 | 2 |
| R2 | ag | 555 | 0 | 0 | 555 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 555 | 0 | 0 | 555 | 14 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 2187 | 0 | 0 | 2187 | 0 | 0.0000 | 0.0000 | 0.0000 | 1 |
| R2 | g_e2 | 2187 | 0 | 0 | 2187 | 70 | 0.0000 | 0.0000 | 0.0000 | 7 |
| R3 | ag | 555 | 0 | 0 | 555 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 555 | 1 | 4 | 550 | 15 | -0.5405 | -1.4134 | 0.1802 | 0 |
| R3 | g_ag | 2187 | 0 | 0 | 2187 | 0 | 0.0000 | 0.0000 | 0.0000 | 1 |
| R3 | g_e2 | 2187 | 1 | 16 | 2170 | 52 | -0.6859 | -1.0758 | -0.3223 | 4 |

### flow: t ≥ 2 — costes retenidos de la traza

| Arreglo | Run | Llamadas/turno originales | Llamadas/turno retenidas | Llamadas evitadas | Tokens/turno originales | Tokens/turno retenidos | Turnos con traza conservadora |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R0 | ag | 1.1063 | 1.1045 | 1 | 8778.6306 | 8764.5946 | 0 |
| R0 | base | 1.1640 | 1.1604 | 2 | 1999.2649 | 1971.4252 | 0 |
| R0 | g_ag | 1.1335 | 1.1111 | 49 | 8991.8514 | 8814.4106 | 1 |
| R0 | g_e2 | 1.2254 | 1.1888 | 80 | 2539.0082 | 2250.2702 | 7 |
| R1 | ag | 1.1063 | 1.1045 | 1 | 8778.6306 | 8764.5946 | 0 |
| R1 | base | 1.1640 | 1.0216 | 79 | 1999.2649 | 863.4216 | 0 |
| R1 | g_ag | 1.1335 | 1.1111 | 49 | 8991.8514 | 8814.4106 | 1 |
| R1 | g_e2 | 1.2254 | 1.0219 | 445 | 2539.0082 | 922.2524 | 2 |
| R2 | ag | 1.1063 | 1.1045 | 1 | 8778.6306 | 8764.5946 | 0 |
| R2 | base | 1.1640 | 1.1604 | 2 | 1999.2649 | 1971.4252 | 0 |
| R2 | g_ag | 1.1335 | 1.1111 | 49 | 8991.8514 | 8814.4106 | 1 |
| R2 | g_e2 | 1.2254 | 1.1888 | 80 | 2539.0082 | 2250.2702 | 7 |
| R3 | ag | 1.1063 | 1.1045 | 1 | 8778.6306 | 8764.5946 | 0 |
| R3 | base | 1.1640 | 1.0739 | 50 | 1999.2649 | 1279.5405 | 0 |
| R3 | g_ag | 1.1335 | 1.1111 | 49 | 8991.8514 | 8814.4106 | 1 |
| R3 | g_e2 | 1.2254 | 1.1271 | 215 | 2539.0082 | 1761.3786 | 4 |

### flow: turno 1 — contra run almacenado

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| V0 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| V1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | g_ag | 900 | 26 | 0 | 874 | 32 | 2.8889 | 1.8889 | 4.0000 | 1 |
| V1 | g_e2 | 900 | 26 | 0 | 874 | 32 | 2.8889 | 1.8889 | 4.0000 | 1 |
| V2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 900 | 19 | 1 | 880 | 25 | 2.0000 | 1.1111 | 3.0000 | 0 |
| V2 | g_e2 | 900 | 19 | 1 | 880 | 25 | 2.0000 | 1.1111 | 3.0000 | 0 |
| V3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | g_ag | 900 | 28 | 1 | 871 | 36 | 3.0000 | 1.8889 | 4.2222 | 1 |
| V3 | g_e2 | 900 | 28 | 1 | 871 | 36 | 3.0000 | 1.8889 | 4.2222 | 1 |
| V4 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | g_ag | 900 | 28 | 1 | 871 | 40 | 3.0000 | 1.8889 | 4.2222 | 2 |
| V4 | g_e2 | 900 | 28 | 1 | 871 | 40 | 3.0000 | 1.8889 | 4.2222 | 2 |
| R0 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R0 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R1 | g_e2 | 900 | 16 | 1 | 883 | 21 | 1.6667 | 0.7778 | 2.5556 | 0 |
| R2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R2 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_ag | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |
| R3 | g_e2 | 900 | 16 | 0 | 884 | 19 | 1.7778 | 0.8889 | 2.6667 | 0 |

### flow: turno 1 — incrementos frente a V0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V1 | g_ag | 900 | 10 | 0 | 890 | 13 | 1.1111 | 0.4444 | 1.7778 | 1 |
| V1 | g_e2 | 900 | 10 | 0 | 890 | 13 | 1.1111 | 0.4444 | 1.7778 | 1 |
| V2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V2 | g_ag | 900 | 3 | 1 | 896 | 6 | 0.2222 | -0.2222 | 0.6667 | 0 |
| V2 | g_e2 | 900 | 3 | 1 | 896 | 6 | 0.2222 | -0.2222 | 0.6667 | 0 |
| V3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V3 | g_ag | 900 | 12 | 1 | 887 | 17 | 1.2222 | 0.4444 | 2.0000 | 1 |
| V3 | g_e2 | 900 | 12 | 1 | 887 | 17 | 1.2222 | 0.4444 | 2.0000 | 1 |
| V4 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V4 | g_ag | 900 | 12 | 1 | 887 | 21 | 1.2222 | 0.4444 | 2.0000 | 2 |
| V4 | g_e2 | 900 | 12 | 1 | 887 | 21 | 1.2222 | 0.4444 | 2.0000 | 2 |

### flow: turno 1 — incrementos frente a R0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_ag | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | g_e2 | 900 | 0 | 1 | 899 | 2 | -0.1111 | -0.3333 | 0.0000 | 0 |
| R2 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_e2 | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | ag | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 225 | 0 | 0 | 225 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_ag | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | g_e2 | 900 | 0 | 0 | 900 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |

### flow: turno 1 — costes retenidos de la traza

| Arreglo | Run | Llamadas/turno originales | Llamadas/turno retenidas | Llamadas evitadas | Tokens/turno originales | Tokens/turno retenidos | Turnos con traza conservadora |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R0 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R0 | base | 1.1867 | 1.1867 | 0 | 9354.3600 | 9354.3600 | 0 |
| R0 | g_ag | 1.0956 | 1.0800 | 14 | 8622.2567 | 8504.3111 | 0 |
| R0 | g_e2 | 1.1911 | 1.1600 | 28 | 9364.8678 | 9130.9733 | 0 |
| R1 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R1 | base | 1.1867 | 1.1067 | 18 | 9354.3600 | 8698.9333 | 0 |
| R1 | g_ag | 1.0956 | 1.0800 | 14 | 8622.2567 | 8504.3111 | 0 |
| R1 | g_e2 | 1.1911 | 1.0467 | 130 | 9364.8678 | 8234.4244 | 0 |
| R2 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R2 | base | 1.1867 | 1.1867 | 0 | 9354.3600 | 9354.3600 | 0 |
| R2 | g_ag | 1.0956 | 1.0800 | 14 | 8622.2567 | 8504.3111 | 0 |
| R2 | g_e2 | 1.1911 | 1.1600 | 28 | 9364.8678 | 9130.9733 | 0 |
| R3 | ag | 1.0933 | 1.0933 | 0 | 8626.5067 | 8626.5067 | 0 |
| R3 | base | 1.1867 | 1.1333 | 12 | 9354.3600 | 8918.5244 | 0 |
| R3 | g_ag | 1.0956 | 1.0800 | 14 | 8622.2567 | 8504.3111 | 0 |
| R3 | g_e2 | 1.1911 | 1.1178 | 66 | 9364.8678 | 8796.6067 | 0 |

### flow: todos — contra run almacenado

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V0 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| V0 | base | 780 | 1 | 0 | 779 | 1 | 0.1282 | 0.0000 | 0.3896 | 0 |
| V0 | g_ag | 3087 | 62 | 2 | 3023 | 89 | 1.9436 | 1.3112 | 2.6152 | 1 |
| V0 | g_e2 | 3087 | 63 | 1 | 3023 | 86 | 2.0084 | 1.3619 | 2.6905 | 7 |
| V1 | ag | 780 | 2 | 0 | 778 | 8 | 0.2564 | 0.0000 | 0.7792 | 3 |
| V1 | base | 780 | 3 | 0 | 777 | 7 | 0.3846 | 0.0000 | 1.0323 | 2 |
| V1 | g_ag | 3087 | 117 | 5 | 2965 | 161 | 3.6281 | 2.6913 | 4.5958 | 8 |
| V1 | g_e2 | 3087 | 115 | 6 | 2966 | 157 | 3.5309 | 2.5991 | 4.5106 | 14 |
| V2 | ag | 780 | 0 | 0 | 780 | 6 | 0.0000 | 0.0000 | 0.0000 | 3 |
| V2 | base | 780 | 1 | 0 | 779 | 4 | 0.1282 | 0.0000 | 0.3896 | 2 |
| V2 | g_ag | 3087 | 80 | 3 | 3004 | 111 | 2.4943 | 1.7868 | 3.2352 | 1 |
| V2 | g_e2 | 3087 | 79 | 2 | 3006 | 108 | 2.4943 | 1.7846 | 3.2468 | 8 |
| V3 | ag | 780 | 2 | 0 | 778 | 9 | 0.2564 | 0.0000 | 0.7792 | 3 |
| V3 | base | 780 | 3 | 0 | 777 | 7 | 0.3846 | 0.0000 | 1.0323 | 2 |
| V3 | g_ag | 3087 | 128 | 6 | 2953 | 175 | 3.9521 | 2.9783 | 4.9508 | 8 |
| V3 | g_e2 | 3087 | 124 | 7 | 2956 | 170 | 3.7901 | 2.8187 | 4.7990 | 14 |
| V4 | ag | 780 | 2 | 0 | 778 | 10 | 0.2564 | 0.0000 | 0.7792 | 3 |
| V4 | base | 780 | 3 | 0 | 777 | 8 | 0.3846 | 0.0000 | 1.0323 | 2 |
| V4 | g_ag | 3087 | 128 | 6 | 2953 | 184 | 3.9521 | 2.9783 | 4.9508 | 9 |
| V4 | g_e2 | 3087 | 124 | 7 | 2956 | 179 | 3.7901 | 2.8187 | 4.7990 | 15 |
| R0 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R0 | base | 780 | 1 | 0 | 779 | 1 | 0.1282 | 0.0000 | 0.3896 | 0 |
| R0 | g_ag | 3087 | 62 | 2 | 3023 | 89 | 1.9436 | 1.3112 | 2.6152 | 1 |
| R0 | g_e2 | 3087 | 63 | 1 | 3023 | 86 | 2.0084 | 1.3619 | 2.6905 | 7 |
| R1 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 780 | 2 | 7 | 771 | 24 | -0.6410 | -1.4157 | 0.0031 | 0 |
| R1 | g_ag | 3087 | 62 | 2 | 3023 | 89 | 1.9436 | 1.3112 | 2.6152 | 1 |
| R1 | g_e2 | 3087 | 62 | 29 | 2996 | 206 | 1.0690 | 0.3538 | 1.8275 | 2 |
| R2 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 780 | 1 | 0 | 779 | 15 | 0.1282 | 0.0000 | 0.3896 | 0 |
| R2 | g_ag | 3087 | 62 | 2 | 3023 | 89 | 1.9436 | 1.3112 | 2.6152 | 1 |
| R2 | g_e2 | 3087 | 63 | 1 | 3023 | 156 | 2.0084 | 1.3619 | 2.6905 | 7 |
| R3 | ag | 780 | 0 | 0 | 780 | 1 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 780 | 2 | 4 | 774 | 16 | -0.2564 | -0.9009 | 0.3793 | 0 |
| R3 | g_ag | 3087 | 62 | 2 | 3023 | 89 | 1.9436 | 1.3112 | 2.6152 | 1 |
| R3 | g_e2 | 3087 | 64 | 17 | 3006 | 138 | 1.5225 | 0.8173 | 2.2498 | 4 |

### flow: todos — incrementos frente a V0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | ag | 780 | 2 | 0 | 778 | 7 | 0.2564 | 0.0000 | 0.7792 | 3 |
| V1 | base | 780 | 2 | 0 | 778 | 6 | 0.2564 | 0.0000 | 0.7792 | 2 |
| V1 | g_ag | 3087 | 55 | 3 | 3029 | 73 | 1.6845 | 1.0029 | 2.4201 | 8 |
| V1 | g_e2 | 3087 | 52 | 5 | 3030 | 72 | 1.5225 | 0.8483 | 2.2508 | 14 |
| V2 | ag | 780 | 0 | 0 | 780 | 5 | 0.0000 | 0.0000 | 0.0000 | 3 |
| V2 | base | 780 | 0 | 0 | 780 | 3 | 0.0000 | 0.0000 | 0.0000 | 2 |
| V2 | g_ag | 3087 | 18 | 1 | 3068 | 22 | 0.5507 | 0.2586 | 0.8966 | 1 |
| V2 | g_e2 | 3087 | 16 | 1 | 3070 | 22 | 0.4859 | 0.1967 | 0.8154 | 8 |
| V3 | ag | 780 | 2 | 0 | 778 | 8 | 0.2564 | 0.0000 | 0.7792 | 3 |
| V3 | base | 780 | 2 | 0 | 778 | 6 | 0.2564 | 0.0000 | 0.7792 | 2 |
| V3 | g_ag | 3087 | 66 | 4 | 3017 | 87 | 2.0084 | 1.2903 | 2.7922 | 8 |
| V3 | g_e2 | 3087 | 61 | 6 | 3020 | 85 | 1.7817 | 1.0725 | 2.5492 | 14 |
| V4 | ag | 780 | 2 | 0 | 778 | 9 | 0.2564 | 0.0000 | 0.7792 | 3 |
| V4 | base | 780 | 2 | 0 | 778 | 7 | 0.2564 | 0.0000 | 0.7792 | 2 |
| V4 | g_ag | 3087 | 66 | 4 | 3017 | 96 | 2.0084 | 1.2903 | 2.7922 | 9 |
| V4 | g_e2 | 3087 | 61 | 6 | 3020 | 94 | 1.7817 | 1.0725 | 2.5492 | 15 |

### flow: todos — incrementos frente a R0

| Arreglo | Run | n | Ganancias | Pérdidas | Sin cambio EX | SQL cambiado | ΔEX pp | IC95% inferior | IC95% superior | No simulables |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | ag | 780 | 0 | 0 | 780 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R1 | base | 780 | 1 | 7 | 772 | 23 | -0.7692 | -1.5345 | -0.1276 | 0 |
| R1 | g_ag | 3087 | 0 | 0 | 3087 | 0 | 0.0000 | 0.0000 | 0.0000 | 1 |
| R1 | g_e2 | 3087 | 1 | 30 | 3056 | 122 | -0.9394 | -1.3025 | -0.6121 | 2 |
| R2 | ag | 780 | 0 | 0 | 780 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | base | 780 | 0 | 0 | 780 | 14 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R2 | g_ag | 3087 | 0 | 0 | 3087 | 0 | 0.0000 | 0.0000 | 0.0000 | 1 |
| R2 | g_e2 | 3087 | 0 | 0 | 3087 | 70 | 0.0000 | 0.0000 | 0.0000 | 7 |
| R3 | ag | 780 | 0 | 0 | 780 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 |
| R3 | base | 780 | 1 | 4 | 775 | 15 | -0.3846 | -1.0114 | 0.1282 | 0 |
| R3 | g_ag | 3087 | 0 | 0 | 3087 | 0 | 0.0000 | 0.0000 | 0.0000 | 1 |
| R3 | g_e2 | 3087 | 1 | 16 | 3070 | 52 | -0.4859 | -0.7651 | -0.2279 | 4 |

### flow: todos — costes retenidos de la traza

| Arreglo | Run | Llamadas/turno originales | Llamadas/turno retenidas | Llamadas evitadas | Tokens/turno originales | Tokens/turno retenidos | Turnos con traza conservadora |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R0 | ag | 1.1026 | 1.1013 | 1 | 8734.7487 | 8724.7615 | 0 |
| R0 | base | 1.1705 | 1.1679 | 2 | 4120.9269 | 4101.1179 | 0 |
| R0 | g_ag | 1.1224 | 1.1020 | 63 | 8884.0978 | 8724.0026 | 1 |
| R0 | g_e2 | 1.2154 | 1.1804 | 108 | 4529.0547 | 4256.3061 | 7 |
| R1 | ag | 1.1026 | 1.1013 | 1 | 8734.7487 | 8724.7615 | 0 |
| R1 | base | 1.1705 | 1.0462 | 97 | 4120.9269 | 3123.6654 | 0 |
| R1 | g_ag | 1.1224 | 1.1020 | 63 | 8884.0978 | 8724.0026 | 1 |
| R1 | g_e2 | 1.2154 | 1.0292 | 575 | 4529.0547 | 3054.0810 | 2 |
| R2 | ag | 1.1026 | 1.1013 | 1 | 8734.7487 | 8724.7615 | 0 |
| R2 | base | 1.1705 | 1.1679 | 2 | 4120.9269 | 4101.1179 | 0 |
| R2 | g_ag | 1.1224 | 1.1020 | 63 | 8884.0978 | 8724.0026 | 1 |
| R2 | g_e2 | 1.2154 | 1.1804 | 108 | 4529.0547 | 4256.3061 | 7 |
| R3 | ag | 1.1026 | 1.1013 | 1 | 8734.7487 | 8724.7615 | 0 |
| R3 | base | 1.1705 | 1.0910 | 62 | 4120.9269 | 3483.0936 | 0 |
| R3 | g_ag | 1.1224 | 1.1020 | 63 | 8884.0978 | 8724.0026 | 1 |
| R3 | g_e2 | 1.2154 | 1.1244 | 281 | 4529.0547 | 3812.4655 | 4 |

### Caminos — flow, todos los turnos

| Arreglo | Run | Camino | Turnos |
| --- | --- | --- | --- |
| V0 | ag | avoided_correction | 1 |
| V0 | ag | unchanged | 779 |
| V0 | base | avoided_escalation | 1 |
| V0 | base | unchanged | 779 |
| V0 | g_ag | avoided_correction | 63 |
| V0 | g_ag | correction_fixed | 1 |
| V0 | g_ag | first_fixed | 25 |
| V0 | g_ag | not_simulable_correction | 1 |
| V0 | g_ag | unchanged | 2997 |
| V0 | g_e2 | avoided_correction | 3 |
| V0 | g_e2 | avoided_escalation | 54 |
| V0 | g_e2 | first_fixed | 30 |
| V0 | g_e2 | not_simulable_correction | 1 |
| V0 | g_e2 | not_simulable_escalated | 6 |
| V0 | g_e2 | unchanged | 2993 |
| V1 | ag | avoided_correction | 4 |
| V1 | ag | first_fixed | 1 |
| V1 | ag | not_simulable_first | 3 |
| V1 | ag | unchanged | 772 |
| V1 | base | avoided_correction | 1 |
| V1 | base | avoided_escalation | 4 |
| V1 | base | first_fixed | 1 |
| V1 | base | not_simulable_escalated | 2 |
| V1 | base | unchanged | 772 |
| V1 | g_ag | avoided_correction | 114 |
| V1 | g_ag | correction_fixed | 2 |
| V1 | g_ag | first_fixed | 38 |
| V1 | g_ag | not_simulable_correction | 1 |
| V1 | g_ag | not_simulable_first | 7 |
| V1 | g_ag | unchanged | 2925 |
| V1 | g_e2 | avoided_correction | 5 |
| V1 | g_e2 | avoided_escalation | 104 |
| V1 | g_e2 | correction_fixed | 1 |
| V1 | g_e2 | first_fixed | 41 |
| V1 | g_e2 | not_simulable_escalated | 13 |
| V1 | g_e2 | not_simulable_first | 1 |
| V1 | g_e2 | unchanged | 2922 |
| V2 | ag | avoided_correction | 2 |
| V2 | ag | first_fixed | 1 |
| V2 | ag | not_simulable_first | 3 |
| V2 | ag | unchanged | 774 |
| V2 | base | avoided_escalation | 1 |
| V2 | base | first_fixed | 1 |
| V2 | base | not_simulable_escalated | 2 |
| V2 | base | unchanged | 776 |
| V2 | g_ag | avoided_correction | 80 |
| V2 | g_ag | correction_fixed | 1 |
| V2 | g_ag | first_fixed | 30 |
| V2 | g_ag | not_simulable_correction | 1 |
| V2 | g_ag | unchanged | 2975 |
| V2 | g_e2 | avoided_correction | 4 |
| V2 | g_e2 | avoided_escalation | 69 |
| V2 | g_e2 | first_fixed | 36 |
| V2 | g_e2 | not_simulable_correction | 1 |
| V2 | g_e2 | not_simulable_escalated | 7 |
| V2 | g_e2 | unchanged | 2970 |
| V3 | ag | avoided_correction | 5 |
| V3 | ag | first_fixed | 1 |
| V3 | ag | not_simulable_first | 3 |
| V3 | ag | unchanged | 771 |
| V3 | base | avoided_correction | 1 |
| V3 | base | avoided_escalation | 4 |
| V3 | base | first_fixed | 1 |
| V3 | base | not_simulable_escalated | 2 |
| V3 | base | unchanged | 772 |
| V3 | g_ag | avoided_correction | 125 |
| V3 | g_ag | correction_fixed | 2 |
| V3 | g_ag | first_fixed | 41 |
| V3 | g_ag | not_simulable_correction | 1 |
| V3 | g_ag | not_simulable_first | 7 |
| V3 | g_ag | unchanged | 2911 |
| V3 | g_e2 | avoided_correction | 5 |
| V3 | g_e2 | avoided_escalation | 113 |
| V3 | g_e2 | correction_fixed | 1 |
| V3 | g_e2 | first_fixed | 45 |
| V3 | g_e2 | not_simulable_escalated | 13 |
| V3 | g_e2 | not_simulable_first | 1 |
| V3 | g_e2 | unchanged | 2909 |
| V4 | ag | avoided_correction | 5 |
| V4 | ag | first_fixed | 2 |
| V4 | ag | not_simulable_first | 3 |
| V4 | ag | unchanged | 770 |
| V4 | base | avoided_correction | 1 |
| V4 | base | avoided_escalation | 4 |
| V4 | base | first_fixed | 2 |
| V4 | base | not_simulable_escalated | 2 |
| V4 | base | unchanged | 771 |
| V4 | g_ag | avoided_correction | 125 |
| V4 | g_ag | correction_fixed | 2 |
| V4 | g_ag | first_fixed | 49 |
| V4 | g_ag | not_simulable_correction | 1 |
| V4 | g_ag | not_simulable_first | 8 |
| V4 | g_ag | unchanged | 2902 |
| V4 | g_e2 | avoided_correction | 5 |
| V4 | g_e2 | avoided_escalation | 113 |
| V4 | g_e2 | correction_fixed | 1 |
| V4 | g_e2 | first_fixed | 53 |
| V4 | g_e2 | not_simulable_escalated | 14 |
| V4 | g_e2 | not_simulable_first | 1 |
| V4 | g_e2 | unchanged | 2900 |
| R0 | ag | avoided_correction | 1 |
| R0 | ag | unchanged | 779 |
| R0 | base | avoided_escalation | 1 |
| R0 | base | unchanged | 779 |
| R0 | g_ag | avoided_correction | 63 |
| R0 | g_ag | correction_fixed | 1 |
| R0 | g_ag | first_fixed | 25 |
| R0 | g_ag | not_simulable_correction | 1 |
| R0 | g_ag | unchanged | 2997 |
| R0 | g_e2 | avoided_correction | 3 |
| R0 | g_e2 | avoided_escalation | 54 |
| R0 | g_e2 | first_fixed | 30 |
| R0 | g_e2 | not_simulable_correction | 1 |
| R0 | g_e2 | not_simulable_escalated | 6 |
| R0 | g_e2 | unchanged | 2993 |
| R1 | ag | avoided_correction | 1 |
| R1 | ag | unchanged | 779 |
| R1 | base | R1_kept_restricted | 51 |
| R1 | base | avoided_escalation | 1 |
| R1 | base | unchanged | 728 |
| R1 | g_ag | avoided_correction | 63 |
| R1 | g_ag | correction_fixed | 1 |
| R1 | g_ag | first_fixed | 25 |
| R1 | g_ag | not_simulable_correction | 1 |
| R1 | g_ag | unchanged | 2997 |
| R1 | g_e2 | R1_kept_restricted | 253 |
| R1 | g_e2 | avoided_correction | 1 |
| R1 | g_e2 | avoided_escalation | 54 |
| R1 | g_e2 | first_fixed | 30 |
| R1 | g_e2 | not_simulable_escalated | 2 |
| R1 | g_e2 | unchanged | 2747 |
| R2 | ag | avoided_correction | 1 |
| R2 | ag | unchanged | 779 |
| R2 | base | R2_kept_restricted_after_full | 42 |
| R2 | base | avoided_escalation | 1 |
| R2 | base | unchanged | 737 |
| R2 | g_ag | avoided_correction | 63 |
| R2 | g_ag | correction_fixed | 1 |
| R2 | g_ag | first_fixed | 25 |
| R2 | g_ag | not_simulable_correction | 1 |
| R2 | g_ag | unchanged | 2997 |
| R2 | g_e2 | R2_kept_restricted_after_full | 201 |
| R2 | g_e2 | avoided_correction | 3 |
| R2 | g_e2 | avoided_escalation | 54 |
| R2 | g_e2 | first_fixed | 30 |
| R2 | g_e2 | not_simulable_correction | 1 |
| R2 | g_e2 | not_simulable_escalated | 6 |
| R2 | g_e2 | unchanged | 2792 |
| R3 | ag | avoided_correction | 1 |
| R3 | ag | unchanged | 779 |
| R3 | base | R3_kept_restricted | 32 |
| R3 | base | avoided_escalation | 1 |
| R3 | base | unchanged | 747 |
| R3 | g_ag | avoided_correction | 63 |
| R3 | g_ag | correction_fixed | 1 |
| R3 | g_ag | first_fixed | 25 |
| R3 | g_ag | not_simulable_correction | 1 |
| R3 | g_ag | unchanged | 2997 |
| R3 | g_e2 | R3_kept_restricted | 96 |
| R3 | g_e2 | avoided_correction | 3 |
| R3 | g_e2 | avoided_escalation | 54 |
| R3 | g_e2 | first_fixed | 30 |
| R3 | g_e2 | not_simulable_correction | 1 |
| R3 | g_e2 | not_simulable_escalated | 3 |
| R3 | g_e2 | unchanged | 2900 |

## Diagnósticos de búsqueda

| Run | Variante | Evento por SQL único y base | Conteo |
| --- | --- | --- | --- |
| ag | V1 | no_extra_match | 22 |
| ag | V1 | substring | 6 |
| ag | V2 | fuzzy | 4 |
| ag | V2 | no_extra_match | 25 |
| ag | V3 | fuzzy | 1 |
| ag | V3 | no_extra_match | 21 |
| ag | V3 | substring | 6 |
| ag | V4 | fuzzy | 1 |
| ag | V4 | like_replaced | 1 |
| ag | V4 | no_extra_match | 21 |
| ag | V4 | substring | 7 |
| ag | V4 | substring_ambiguous | 5 |
| base | V1 | no_extra_match | 24 |
| base | V1 | substring | 7 |
| base | V2 | fuzzy | 3 |
| base | V2 | no_extra_match | 28 |
| base | V3 | no_extra_match | 24 |
| base | V3 | substring | 7 |
| base | V4 | like_replaced | 1 |
| base | V4 | no_extra_match | 24 |
| base | V4 | substring | 8 |
| base | V4 | substring_ambiguous | 5 |
| g_ag | V1 | no_extra_match | 175 |
| g_ag | V1 | substring | 76 |
| g_ag | V1 | substring_ambiguous | 9 |
| g_ag | V2 | fuzzy | 22 |
| g_ag | V2 | fuzzy_cap_skip | 1 |
| g_ag | V2 | fuzzy_tie | 3 |
| g_ag | V2 | no_extra_match | 242 |
| g_ag | V3 | fuzzy | 14 |
| g_ag | V3 | fuzzy_cap_skip | 1 |
| g_ag | V3 | fuzzy_tie | 3 |
| g_ag | V3 | no_extra_match | 156 |
| g_ag | V3 | substring | 76 |
| g_ag | V3 | substring_ambiguous | 9 |
| g_ag | V4 | fuzzy | 14 |
| g_ag | V4 | fuzzy_cap_skip | 1 |
| g_ag | V4 | fuzzy_tie | 3 |
| g_ag | V4 | like_replaced | 10 |
| g_ag | V4 | no_extra_match | 167 |
| g_ag | V4 | substring | 83 |
| g_ag | V4 | substring_ambiguous | 43 |
| g_e2 | V1 | no_extra_match | 197 |
| g_e2 | V1 | substring | 101 |
| g_e2 | V1 | substring_ambiguous | 12 |
| g_e2 | V2 | fuzzy | 25 |
| g_e2 | V2 | fuzzy_cap_skip | 3 |
| g_e2 | V2 | fuzzy_tie | 4 |
| g_e2 | V2 | no_extra_match | 287 |
| g_e2 | V3 | fuzzy | 14 |
| g_e2 | V3 | fuzzy_cap_skip | 2 |
| g_e2 | V3 | fuzzy_tie | 4 |
| g_e2 | V3 | no_extra_match | 176 |
| g_e2 | V3 | substring | 101 |
| g_e2 | V3 | substring_ambiguous | 12 |
| g_e2 | V4 | fuzzy | 14 |
| g_e2 | V4 | fuzzy_cap_skip | 2 |
| g_e2 | V4 | fuzzy_tie | 4 |
| g_e2 | V4 | like_replaced | 10 |
| g_e2 | V4 | no_extra_match | 192 |
| g_e2 | V4 | substring | 108 |
| g_e2 | V4 | substring_ambiguous | 48 |

## Límites

- Los turnos posteriores conservan el historial original en ambos modos. No se generan llamadas ni historiales contrafactuales.
- La reproducción de correcciones sigue la intervención antes de cada paso de C; la implementación actual aplica ValueFixer a la corrección después de seleccionarla. No constituye una reproducción literal de ese detalle.
- Los caminos no simulables conservan el SQL final reparado; los costes asociados retienen la traza completa y no estiman el contenido de prompts que habrían cambiado.
- Los conteos de llamadas son los registros de generación/corrección; no incluyen reintentos. R2 mantiene las llamadas del escalado aunque elija el SQL restringido.
- La igualdad entre cadenas SQL determina los turnos cambiados, incluida su reformateación por sqlglot. EX procede de score_turn; las filas guardadas están truncadas a 100, pero EX se reevalúa con el evaluador oficial y no comparando esas filas.
- La confianza se calcula en ambos modos con la misma regla, usando pérdidas de todos los turnos; el IC positivo por sí solo no garantiza ausencia de daños individuales.
- No se ajustan umbrales ni se seleccionan candidatos para S5. Los resultados de CoSQL se publican exclusivamente como agregados.
