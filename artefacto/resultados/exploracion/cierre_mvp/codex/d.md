# Análisis D — hechos de cierre MVP

## Sanidad

| Run | Turnos | Acuerdo EX % |
| --- | --- | --- |
| ag | 780 | 100.0000 |
| base | 780 | 100.0000 |
| g_ag | 3087 | 100.0000 |
| g_e2 | 3087 | 100.0000 |

## Criterios operativos

- **binding**: Cota estructural condicional: fallos EX con tablas físicas distintas o conjunto de columnas calificadas distinto entre predicción y oro; roles no intervienen en esta comparación. Se cuentan diferencias por separado, unión sin duplicados y fallos con parsing incompleto. Cota ampliada = unión con los fallos no analizables, sin duplicados. No identifica causa ni garantiza reparación. Se acompaña selection_error y categorías de clasificar importados sin cambios.
- **fallback**: Evento: agentic.escalated. Se separan disparos empty de error/timeout y si el DDL inicial era realmente restringido o completo; remove_restricted_only excluye los eventos cuyo DDL inicial ya era completo. Su matriz se conserva por separado. Quitar el respaldo sustituye la salida final por escalated.first.sql, sin corregirlo; el resto de turnos conserva su salida. Ag no tiene este escalado: su efecto es cero por construcción, no evidencia de inutilidad.
- **fallback_comparison**: Aciertos/fallos del primero y del final, matriz EX primero→final, ganancias y pérdidas del respaldo en los turnos activados. Δ de quitarlo usa TODOS los turnos del estrato, con bootstrap pareado por diálogo 10000/2026; se informa también quitar solo los disparos por vacío. Sin ValueFixer.
- **first_attempt_supplement**: Suplemento separado: usar el primer intento de cualquier configuración (escalated.first si existe, agentic.first en otro caso), eliminando también correcciones de Ag. No se denomina escalado a estas correcciones.
- **history_atoms**: SqlElementExtractor contra el esquema real: átomos de tablas, columnas con rol, filtros (columna, operador, literal) y uniones. Se compara oro actual G, oro previo P y unión del oro anterior a t−1 O. Requiere parse correcto de todo el prefijo. No utiliza oro para generar SQL ni decide por EX.
- **history_bounds**: Las cotas son CONDICIONALES al proxy y a reparar/perder todos sus casos; no son cotas demostradas de un experimento de ventana. Las preguntas actuales pueden explicitar elementos antiguos y los datos no anotan dependencia conversacional. Se cuentan prefijos no analizables y se informa el límite trivial de todos los fallos. Los IC remuestrean el escenario hipotético fijado, no validan su hipótesis.
- **history_only_previous_proxy**: Coincidencias históricas H=G∩(P∪O). Proxy de dependencia solo del previo: H no vacío y G∩(O−P) vacío. La cota optimista cuenta fallos EX en ese grupo y supone repararlos todos. Se separa t≥3: en t=2 recortar a un turno no elimina historial y no puede atribuirse a ese recorte una reparación.
- **history_risk_proxy**: Riesgo observable: aciertos EX con G∩(O−P) no vacío, es decir, átomos del oro que reaparecen desde un turno más antiguo y no están en el previo. Se muestra también sensibilidad usando solo átomos de filtros con valores. Una recurrencia de SQL no demuestra una referencia discursiva.
- **missing_visible**: En fallos EX, tablas del oro ausentes del SQL final: se cuentan incidencias turno–tabla y turnos. Se distinguen las visibles en el DDL inicial y en el DDL que produjo la salida final (completo si hubo escalado). Tablas omitidas por el SQL pese a estar visibles no son fallos de recuperación del subesquema.
- **sql_change**: Igualdad textual exacta del SQL final entre pares ag/base y g_ag/g_e2 alineados por (dialogue_index,turn), con desglose de EX. No implica diferencia semántica ni causalidad de E2 aislada: los historiales predichos son propios.
- **table_recall**: Tablas físicas del oro extraídas con sqlglot, excluyendo alias CTE. Recall micro=Σ|oro∩DDL inicial|/Σ|oro| y macro=media por turno; cobertura completa por turno. En Ag el DDL es completo. En Ag+E2 restricted.full_schema implica completo; en caso contrario se usan restricted.tables. Se informa el estrato realmente restringido por separado.

## t ≥ 2

### Respaldo a esquema completo

| Run | n | Activado | Vacío | Error | DDL restringido / completo | Primero correcto / fallo | Final correcto / fallo | Ganancias respaldo | Pérdidas respaldo | Δ quitar pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 555 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| base | 555 | 52 | 43 | 9 | 52 / 0 | 17 / 35 | 27 / 25 | 11 | 1 | -1.8018 | -3.1858 | -0.5445 |
| g_ag | 2187 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_e2 | 2187 | 273 | 242 | 31 | 268 / 5 | 36 / 237 | 73 / 200 | 38 | 1 | -1.6918 | -2.2523 | -1.1542 |

| Run | Intervención | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- |
| ag | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| ag | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| ag | first_attempt_without_any_repair_supplement | 0 | 7 | -1.2613 | -2.2968 | -0.3663 |
| base | remove_empty_only | 1 | 7 | -1.0811 | -2.1544 | -0.1789 |
| base | remove_restricted_only | 1 | 11 | -1.8018 | -3.1858 | -0.5445 |
| base | first_attempt_without_any_repair_supplement | 1 | 11 | -1.8018 | -3.1858 | -0.5445 |
| g_ag | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_ag | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_ag | first_attempt_without_any_repair_supplement | 0 | 32 | -1.4632 | -1.9843 | -0.9991 |
| g_e2 | remove_empty_only | 1 | 29 | -1.2803 | -1.7907 | -0.8130 |
| g_e2 | remove_restricted_only | 1 | 37 | -1.6461 | -2.1978 | -1.1236 |
| g_e2 | first_attempt_without_any_repair_supplement | 1 | 38 | -1.6918 | -2.2523 | -1.1542 |

### Historial: cotas condicionales al proxy

| Run | Átomos | Elegibles | No analizables | Fallos solo previo | De ellos t=2 | Cota accionable t≥3 | Δ reparar cota pp | IC inferior | IC superior | Aciertos riesgo remoto | Δ perder riesgo pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | all_atoms | 555 | 0 | 180 | 72 | 108 | 19.4595 | 15.9773 | 22.9947 | 14 | -2.5225 |
| ag | values_only | 555 | 0 | 43 | 13 | 30 | 5.4054 | 3.4420 | 7.5092 | 3 | -0.5405 |
| base | all_atoms | 555 | 0 | 170 | 68 | 102 | 18.3784 | 15.0090 | 21.8412 | 13 | -2.3423 |
| base | values_only | 555 | 0 | 39 | 12 | 27 | 4.8649 | 3.0466 | 6.8345 | 2 | -0.3604 |
| g_ag | all_atoms | 2187 | 0 | 645 | 292 | 353 | 16.1408 | 14.5153 | 17.8164 | 214 | -9.7851 |
| g_ag | values_only | 2187 | 0 | 194 | 71 | 123 | 5.6241 | 4.5308 | 6.8173 | 32 | -1.4632 |
| g_e2 | all_atoms | 2187 | 0 | 629 | 281 | 348 | 15.9122 | 14.2990 | 17.5309 | 227 | -10.3795 |
| g_e2 | values_only | 2187 | 0 | 179 | 65 | 114 | 5.2126 | 4.1357 | 6.3754 | 39 | -1.7833 |

### Vinculación y visibilidad

| Run | Fallos | Diferencia tablas | Diferencia columnas | Unión | Parsing incompleto | Cota ampliada | selection_error | Cota unión pp | Tablas omitidas | Visibles DDL inicial | Visibles DDL final | Turnos con omisión |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 198 | 61 | 136 | 146 | 10 | 150 | 79 | 26.3063 | 50 | 50 | 50 | 38 |
| base | 189 | 55 | 133 | 142 | 4 | 143 | 77 | 25.5856 | 41 | 27 | 31 | 30 |
| g_ag | 789 | 302 | 513 | 576 | 12 | 580 | 213 | 26.3374 | 141 | 141 | 141 | 122 |
| g_e2 | 764 | 306 | 512 | 567 | 8 | 569 | 193 | 25.9259 | 151 | 135 | 139 | 133 |

| Run | Estrato DDL | Turnos | Oro analizable no vacío | Tablas oro | Cubiertas | Faltantes | Recall micro % | Recall macro % | Turnos cobertura completa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| ag | initial_all | 555 | 555 | 917 | 917 | 0 | 100.0000 | 100.0000 | 555 |
| base | actually_restricted | 554 | 554 | 914 | 895 | 19 | 97.9212 | 98.6462 | 539 |
| base | initial_all | 555 | 555 | 917 | 898 | 19 | 97.9280 | 98.6486 | 540 |
| g_ag | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| g_ag | initial_all | 2187 | 2187 | 3191 | 3191 | 0 | 100.0000 | 100.0000 | 2187 |
| g_e2 | actually_restricted | 2178 | 2178 | 3179 | 3156 | 23 | 99.2765 | 99.4299 | 2157 |
| g_e2 | initial_all | 2187 | 2187 | 3191 | 3168 | 23 | 99.2792 | 99.4323 | 2166 |

### SQL cambiado entre Ag y Ag+E2

| Par | Turnos | SQL cambiado | % | Incorrecto→correcto | Correcto→incorrecto |
| --- | --- | --- | --- | --- | --- |
| ag__base | 555 | 279 | 50.2703 | 32 | 23 |
| g_ag__g_e2 | 2187 | 1011 | 46.2277 | 108 | 83 |

## turno 1

### Respaldo a esquema completo

| Run | n | Activado | Vacío | Error | DDL restringido / completo | Primero correcto / fallo | Final correcto / fallo | Ganancias respaldo | Pérdidas respaldo | Δ quitar pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 225 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| base | 225 | 21 | 9 | 12 | 0 / 21 | 5 / 16 | 12 / 9 | 7 | 0 | -3.1111 | -5.7778 | -0.8889 |
| g_ag | 900 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_e2 | 900 | 86 | 65 | 21 | 0 / 86 | 15 / 71 | 25 / 61 | 10 | 0 | -1.1111 | -1.8889 | -0.4444 |

| Run | Intervención | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- |
| ag | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| ag | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| ag | first_attempt_without_any_repair_supplement | 0 | 7 | -3.1111 | -5.7778 | -0.8889 |
| base | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| base | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| base | first_attempt_without_any_repair_supplement | 0 | 7 | -3.1111 | -5.7778 | -0.8889 |
| g_ag | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_ag | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_ag | first_attempt_without_any_repair_supplement | 0 | 10 | -1.1111 | -1.8889 | -0.4444 |
| g_e2 | remove_empty_only | 0 | 1 | -0.1111 | -0.3333 | 0.0000 |
| g_e2 | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_e2 | first_attempt_without_any_repair_supplement | 0 | 10 | -1.1111 | -1.8889 | -0.4444 |

### Historial: cotas condicionales al proxy

| Run | Átomos | Elegibles | No analizables | Fallos solo previo | De ellos t=2 | Cota accionable t≥3 | Δ reparar cota pp | IC inferior | IC superior | Aciertos riesgo remoto | Δ perder riesgo pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | all_atoms | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| ag | values_only | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| base | all_atoms | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| base | values_only | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| g_ag | all_atoms | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| g_ag | values_only | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| g_e2 | all_atoms | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |
| g_e2 | values_only | 0 | 0 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 | 0 | 0.0000 |

### Vinculación y visibilidad

| Run | Fallos | Diferencia tablas | Diferencia columnas | Unión | Parsing incompleto | Cota ampliada | selection_error | Cota unión pp | Tablas omitidas | Visibles DDL inicial | Visibles DDL final | Turnos con omisión |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 46 | 28 | 35 | 40 | 1 | 40 | 0 | 17.7778 | 22 | 22 | 22 | 19 |
| base | 46 | 28 | 35 | 40 | 1 | 40 | 0 | 17.7778 | 22 | 22 | 22 | 19 |
| g_ag | 235 | 109 | 168 | 185 | 7 | 189 | 0 | 20.5556 | 91 | 91 | 91 | 74 |
| g_e2 | 235 | 109 | 168 | 185 | 7 | 189 | 0 | 20.5556 | 91 | 91 | 91 | 74 |

| Run | Estrato DDL | Turnos | Oro analizable no vacío | Tablas oro | Cubiertas | Faltantes | Recall micro % | Recall macro % | Turnos cobertura completa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| ag | initial_all | 225 | 225 | 279 | 279 | 0 | 100.0000 | 100.0000 | 225 |
| base | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| base | initial_all | 225 | 225 | 279 | 279 | 0 | 100.0000 | 100.0000 | 225 |
| g_ag | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| g_ag | initial_all | 900 | 900 | 1232 | 1232 | 0 | 100.0000 | 100.0000 | 900 |
| g_e2 | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| g_e2 | initial_all | 900 | 900 | 1232 | 1232 | 0 | 100.0000 | 100.0000 | 900 |

### SQL cambiado entre Ag y Ag+E2

| Par | Turnos | SQL cambiado | % | Incorrecto→correcto | Correcto→incorrecto |
| --- | --- | --- | --- | --- | --- |
| ag__base | 225 | 0 | 0.0000 | 0 | 0 |
| g_ag__g_e2 | 900 | 0 | 0.0000 | 0 | 0 |

## todos

### Respaldo a esquema completo

| Run | n | Activado | Vacío | Error | DDL restringido / completo | Primero correcto / fallo | Final correcto / fallo | Ganancias respaldo | Pérdidas respaldo | Δ quitar pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 780 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| base | 780 | 73 | 52 | 21 | 52 / 21 | 22 / 51 | 39 / 34 | 18 | 1 | -2.1795 | -3.3079 | -1.1568 |
| g_ag | 3087 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_e2 | 3087 | 359 | 307 | 52 | 268 / 91 | 51 / 308 | 98 / 261 | 48 | 1 | -1.5225 | -1.9743 | -1.1107 |

| Run | Intervención | Ganancias | Pérdidas | ΔEX pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- |
| ag | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| ag | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| ag | first_attempt_without_any_repair_supplement | 0 | 14 | -1.7949 | -2.8205 | -0.8986 |
| base | remove_empty_only | 1 | 7 | -0.7692 | -1.5345 | -0.1276 |
| base | remove_restricted_only | 1 | 11 | -1.2821 | -2.2757 | -0.3866 |
| base | first_attempt_without_any_repair_supplement | 1 | 18 | -2.1795 | -3.3079 | -1.1568 |
| g_ag | remove_empty_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_ag | remove_restricted_only | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |
| g_ag | first_attempt_without_any_repair_supplement | 0 | 42 | -1.3605 | -1.7962 | -0.9734 |
| g_e2 | remove_empty_only | 1 | 30 | -0.9394 | -1.3021 | -0.6100 |
| g_e2 | remove_restricted_only | 1 | 37 | -1.1662 | -1.5554 | -0.7985 |
| g_e2 | first_attempt_without_any_repair_supplement | 1 | 48 | -1.5225 | -1.9743 | -1.1107 |

### Historial: cotas condicionales al proxy

| Run | Átomos | Elegibles | No analizables | Fallos solo previo | De ellos t=2 | Cota accionable t≥3 | Δ reparar cota pp | IC inferior | IC superior | Aciertos riesgo remoto | Δ perder riesgo pp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | all_atoms | 555 | 0 | 180 | 72 | 108 | 13.8462 | 11.3402 | 16.4141 | 14 | -1.7949 |
| ag | values_only | 555 | 0 | 43 | 13 | 30 | 3.8462 | 2.4453 | 5.3435 | 3 | -0.3846 |
| base | all_atoms | 555 | 0 | 170 | 68 | 102 | 13.0769 | 10.6598 | 15.5894 | 13 | -1.6667 |
| base | values_only | 555 | 0 | 39 | 12 | 27 | 3.4615 | 2.1711 | 4.8656 | 2 | -0.2564 |
| g_ag | all_atoms | 2187 | 0 | 645 | 292 | 353 | 11.4351 | 10.2671 | 12.6635 | 214 | -6.9323 |
| g_ag | values_only | 2187 | 0 | 194 | 71 | 123 | 3.9845 | 3.2070 | 4.8387 | 32 | -1.0366 |
| g_e2 | all_atoms | 2187 | 0 | 629 | 281 | 348 | 11.2731 | 10.1082 | 12.4522 | 227 | -7.3534 |
| g_e2 | values_only | 2187 | 0 | 179 | 65 | 114 | 3.6929 | 2.9268 | 4.5253 | 39 | -1.2634 |

### Vinculación y visibilidad

| Run | Fallos | Diferencia tablas | Diferencia columnas | Unión | Parsing incompleto | Cota ampliada | selection_error | Cota unión pp | Tablas omitidas | Visibles DDL inicial | Visibles DDL final | Turnos con omisión |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 244 | 89 | 171 | 186 | 11 | 190 | 79 | 23.8462 | 72 | 72 | 72 | 57 |
| base | 235 | 83 | 168 | 182 | 5 | 183 | 77 | 23.3333 | 63 | 49 | 53 | 49 |
| g_ag | 1024 | 411 | 681 | 761 | 19 | 769 | 213 | 24.6518 | 232 | 232 | 232 | 196 |
| g_e2 | 999 | 415 | 680 | 752 | 15 | 758 | 193 | 24.3602 | 242 | 226 | 230 | 207 |

| Run | Estrato DDL | Turnos | Oro analizable no vacío | Tablas oro | Cubiertas | Faltantes | Recall micro % | Recall macro % | Turnos cobertura completa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| ag | initial_all | 780 | 780 | 1196 | 1196 | 0 | 100.0000 | 100.0000 | 780 |
| base | actually_restricted | 554 | 554 | 914 | 895 | 19 | 97.9212 | 98.6462 | 539 |
| base | initial_all | 780 | 780 | 1196 | 1177 | 19 | 98.4114 | 99.0385 | 765 |
| g_ag | actually_restricted | 0 | 0 | 0 | 0 | 0 | null | null | 0 |
| g_ag | initial_all | 3087 | 3087 | 4423 | 4423 | 0 | 100.0000 | 100.0000 | 3087 |
| g_e2 | actually_restricted | 2178 | 2178 | 3179 | 3156 | 23 | 99.2765 | 99.4299 | 2157 |
| g_e2 | initial_all | 3087 | 3087 | 4423 | 4400 | 23 | 99.4800 | 99.5978 | 3066 |

### SQL cambiado entre Ag y Ag+E2

| Par | Turnos | SQL cambiado | % | Incorrecto→correcto | Correcto→incorrecto |
| --- | --- | --- | --- | --- | --- |
| ag__base | 780 | 279 | 35.7692 | 32 | 23 |
| g_ag__g_e2 | 3087 | 1011 | 32.7502 | 108 | 83 |

## Evidencia previa

- A1 MVP-4: false; MVP-5: false.
- B1: {'F1': False, 'F2': False, 'F3': False, 'F4': False}; B2: false.
- C: {'C1': True, 'C2': True}.

### E: V3 en t≥2, incremento pareado sobre V0

| Run | Modo | Δ total pp | Ganancias adicionales | Pérdidas adicionales | Δ adicional pp | IC inferior | IC superior |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ag | final_sql | 0.3604 | 2 | 0 | 0.3604 | 0.0000 | 1.1009 |
| ag | flow | 0.3604 | 2 | 0 | 0.3604 | 0.0000 | 1.1009 |
| base | final_sql | 0.3604 | 2 | 0 | 0.3604 | 0.0000 | 1.1009 |
| base | flow | 0.5405 | 2 | 0 | 0.3604 | 0.0000 | 1.1009 |
| g_ag | final_sql | 4.3896 | 54 | 3 | 2.3320 | 1.4808 | 3.2374 |
| g_ag | flow | 4.3438 | 54 | 3 | 2.3320 | 1.4808 | 3.2374 |
| g_e2 | final_sql | 4.0695 | 50 | 4 | 2.1033 | 1.2700 | 3.0082 |
| g_e2 | flow | 4.1152 | 49 | 5 | 2.0119 | 1.1894 | 2.9158 |


## Límites

- No se regeneran historiales, prompts ni llamadas. Los contrafactuales conservan los turnos posteriores originales.
- No hay anotaciones de dependencia discursiva: las cotas de historial son proxies estructurales, no una prueba de que un turno necesite o no contexto remoto.
- Los cambios de tablas/columnas son una cota condicional de oportunidad, no un diagnóstico causal de vinculación; diferencias SQL pueden ser equivalentes y errores de lógica pueden coexistir.
- Los IC describen remuestreo de diálogos de estas muestras ya observadas; no son validación independiente de la selección S5.
- Los DDL se infieren de la traza de restricted y del código del escalado; no se dispone del texto completo de cada prompt almacenado. La ejecución final con esquema completo no demuestra que el modelo haya usado toda esa información.
- EX se reevalúa con score_turn, no comparando las primeras 100 filas guardadas. No se aplica búsqueda de valores en D; E estudió las reglas de respaldo encima de V0.
