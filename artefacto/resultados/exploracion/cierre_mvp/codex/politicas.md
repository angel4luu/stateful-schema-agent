# Análisis B: políticas sin gold y validación por diálogo

Se evalúa la selección de salidas existentes. El gold solo interviene a través del EX almacenado al elegir políticas con los folds de entrenamiento y al medir sus resultados; ninguna regla recibe EX, QM ni gold_sql.

Muestra: 225 diálogos y 780 turnos de SParC train. Se utilizan 5 folds, semilla 2026, y 10000 remuestras pareadas por diálogo para intervalos de nivel 0.95.

| Run | Identificador |
| --- | --- |
| ag | 20261202-175141_A-min_train_s2026 |
| base | 20261203-234615_A-min-estado-col_train_s2026 |
| ej1 | 20261209-104114_A-min-estado-col-ej1_train_s2026 |
| ej2 | 20261209-110803_A-min-estado-col-ej2_train_s2026 |
| ej3 | 20261209-114205_A-min-estado-col-ej3_train_s2026 |
| r1 | 20261209-002631_A-min-estado-col-r1_train_s2026 |
| r2 | 20261208-234111_A-min-estado-col-r2_train_s2026 |
| r3 | 20261209-015007_A-min-estado-col-r3_train_s2026 |

## Control de determinismo

Temperatura registrada: 0.0000. Comparaciones elegibles: 640; diferencias: 0; control satisfecho: true.

| Variante | Estrato | Elegibles | SQL idéntico | SQL diferente |
| --- | --- | --- | --- | --- |
| r1 | t ≥ 2 | 14 | 14 | 0 |
| r1 | turno 1 | 204 | 204 | 0 |
| r1 | todos | 218 | 218 | 0 |
| r2 | t ≥ 2 | 1 | 1 | 0 |
| r2 | turno 1 | 204 | 204 | 0 |
| r2 | todos | 205 | 205 | 0 |
| r3 | t ≥ 2 | 13 | 13 | 0 |
| r3 | turno 1 | 204 | 204 | 0 |
| r3 | todos | 217 | 217 | 0 |

El handoff toma la coincidencia de estos controles como supuesto de repetición idéntica de base y, bajo ese supuesto, el voto de repeticiones no cambia la salida.

Se comprueba igualdad textual del SQL final solo en los turnos elegibles. No se ejecutan repeticiones de base; el control no mide otros contextos ni garantiza el comportamiento futuro del proveedor.

## Criterios preestablecidos

B1 por familia: ΔEX fuera de muestra en t≥2 ≥2 pp y límite inferior del IC >0. B2 aplica el mismo criterio solo a F1, como exige el handoff; no se redefine usando el subconjunto de F4 con una llamada.

| Familia | ΔEX t ≥ 2 pp | IC inferior | IC superior | B1 |
| --- | --- | --- | --- | --- |
| F1 | -1.9820 | -5.0000 | 0.9158 | false |
| F2 | -2.1622 | -5.1880 | 0.8803 | false |
| F3 | 0.1802 | -2.2223 | 2.5316 | false |
| F4 | -1.9820 | -4.7796 | 0.7247 | false |

B2 (F1): **false**.

## Resultados agrupados fuera de muestra

Dentro de muestra corresponde a la mejor política elegida y puntuada sobre toda la muestra. La brecha es ΔEX dentro menos ΔEX fuera. La política de cada fold se elige solo con t ≥ 2 de los otros folds.

### t ≥ 2

| Familia | Candidatos | Ganancias | Pérdidas | EX fuera % | ΔEX fuera pp | IC inferior | IC superior | ΔEX dentro pp | Brecha pp | Configuraciones / turno | Llamadas LLM registradas / turno |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | 384 | 23 | 34 | 63.9640 | -1.9820 | -5.0000 | 0.9158 | 0.7207 | 2.7027 | 1.0000 | 1.1568 |
| F2 | 786 | 21 | 33 | 63.7838 | -2.1622 | -5.1880 | 0.8803 | 0.9009 | 3.0631 | 2.0000 | 2.3459 |
| F3 | 57 | 18 | 17 | 66.1261 | 0.1802 | -2.2223 | 2.5316 | 2.1622 | 1.9820 | 3.6054 | 4.4378 |
| F4 | 107082 | 17 | 28 | 63.9640 | -1.9820 | -4.7796 | 0.7247 | 1.6216 | 3.6036 | 2.0000 | 2.5532 |

### turno 1

| Familia | Candidatos | Ganancias | Pérdidas | EX fuera % | ΔEX fuera pp | IC inferior | IC superior | ΔEX dentro pp | Brecha pp | Configuraciones / turno | Llamadas LLM registradas / turno |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | 384 | 0 | 0 | 79.5556 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 1.1867 |
| F2 | 786 | 0 | 4 | 77.7778 | -1.7778 | -3.5556 | -0.4444 | 0.0000 | 1.7778 | 2.0000 | 2.4267 |
| F3 | 57 | 4 | 9 | 77.3333 | -2.2222 | -5.3333 | 0.8889 | -2.2222 | 0.0000 | 3.6000 | 4.3911 |
| F4 | 107082 | 0 | 4 | 77.7778 | -1.7778 | -3.5556 | -0.4444 | 0.0000 | 1.7778 | 2.0000 | 2.4089 |

### todos

| Familia | Candidatos | Ganancias | Pérdidas | EX fuera % | ΔEX fuera pp | IC inferior | IC superior | ΔEX dentro pp | Brecha pp | Configuraciones / turno | Llamadas LLM registradas / turno |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | 384 | 23 | 34 | 68.4615 | -1.4103 | -3.5443 | 0.6485 | 0.5128 | 1.9231 | 1.0000 | 1.1654 |
| F2 | 786 | 21 | 37 | 67.8205 | -2.0513 | -4.3703 | 0.2545 | 0.6410 | 2.6923 | 2.0000 | 2.3692 |
| F3 | 57 | 22 | 26 | 69.3590 | -0.5128 | -2.5511 | 1.4103 | 0.8974 | 1.4103 | 3.6038 | 4.4244 |
| F4 | 107082 | 17 | 32 | 67.9487 | -1.9231 | -4.0819 | 0.1294 | 1.1538 | 3.0769 | 2.0000 | 2.5115 |

## Catálogo y orden de enumeración

Orden de variantes r1,r2,r3,ej1,ej2,ej3. F1/F2: orden de variables y rejillas publicado, umbral ascendente, <= antes de >. F2 empieza por empty, error, empty_or_error. F3: tamaño creciente y combinaciones en orden de variantes. F4: pares i<j del catálogo F1 seguido de F2 para cada variante, excluyendo la misma variable. Empates de puntuación: primer candidato enumerado; sin reajustar umbrales.

| Familia | Candidatos | Con una configuración | Distribución por número de configuraciones |
| --- | --- | --- | --- |
| F1 | 384 | 384 | 1: 384 |
| F2 | 786 | 0 | 2: 786 |
| F3 | 57 | 0 | 3: 15; 4: 20; 5: 15; 6: 6; 7: 1 |
| F4 | 107082 | 10764 | 1: 10764; 2: 96318 |

### F1

Se elige la variante cuando una variable previa cumple <= umbral o > umbral; si no, base. Se genera una sola configuración. No se examinan sus SQL, ejecuciones o escalados para decidir.

### F2

Se generan base y variante; se elige variante si base está vacía, falla, o está vacía/falla; además se enumeran reglas de desacuerdo de resultados AND una comparación de variable previa o posterior. Si la condición es falsa, se conserva base.

### F3

Se genera cada miembro del subconjunto, se elige la clase modal de resultados por pluralidad y se devuelve base ante cualquier empate de clases, aunque base no pertenezca a las clases empatadas. En una clase ganadora se elige el primer miembro en el orden base,r1,r2,r3,ej1,ej2,ej3. Los fallos no forman consenso entre candidatos.

### F4

Conjunción de dos condiciones del catálogo F1+F2 de la misma variante, con nombres de variable distintos. Se mantienen condiciones redundantes o sin activación y no se deduplican según EX ni según los datos. Dos condiciones F1 requieren una configuración; si alguna es F2 se generan ambas, sin atajos de coste.

El JSON enumera todas las condiciones atómicas con identificador, variable, comparación, umbral y requisito de desacuerdo. F4 se reconstruye con todos los pares i<j de esos catálogos según la definición publicada; no se descartan condiciones por su desempeño.

### Rejillas previas

| Variable (orden de enumeración) | Umbrales | Operadores |
| --- | --- | --- |
| turn | 1, 2, 3, 4, 5 | <=, > |
| question_words | 5, 10, 15, 20, 30 | <=, > |
| anaphora | 0.5 | <=, > |
| schema_tables | 1, 3, 5, 10, 20 | <=, > |
| schema_columns | 10, 25, 50, 100, 250 | <=, > |
| state_size | 0, 3, 6, 12, 24 | <=, > |
| restricted | 0.5 | <=, > |
| top_cosine | 0.7, 0.8, 0.85, 0.9, 0.95 | <=, > |
| cosine_gap | 0.01, 0.03, 0.05, 0.1, 0.2 | <=, > |

### Rejillas posteriores

| Variable (orden de enumeración) | Umbrales | Operadores |
| --- | --- | --- |
| base_empty | 0.5 | <=, > |
| base_execution_error | 0.5 | <=, > |
| base_escalated | 0.5 | <=, > |
| base_correction_attempted | 0.5 | <=, > |
| base_correction_selected | 0.5 | <=, > |
| base_parse_ok | 0.5 | <=, > |
| variant_empty | 0.5 | <=, > |
| variant_execution_error | 0.5 | <=, > |
| variant_escalated | 0.5 | <=, > |
| variant_correction_attempted | 0.5 | <=, > |
| variant_correction_selected | 0.5 | <=, > |
| variant_parse_ok | 0.5 | <=, > |
| base_sql_length | 50, 100, 150, 250, 400 | <=, > |
| variant_sql_length | 50, 100, 150, 250, 400 | <=, > |
| change_more_conditions | 0.5 | <=, > |
| change_fewer_conditions | 0.5 | <=, > |
| change_more_selected_columns | 0.5 | <=, > |
| change_fewer_selected_columns | 0.5 | <=, > |
| change_different_tables | 0.5 | <=, > |
| change_added_distinct | 0.5 | <=, > |
| change_added_aggregation_or_grouping | 0.5 | <=, > |
| change_changed_literal_only | 0.5 | <=, > |
| change_other | 0.5 | <=, > |
| change_unparseable | 0.5 | <=, > |

### Subconjuntos de voto

| Política | Miembros | Configuraciones / turno |
| --- | --- | --- |
| F3:base+r1+r2 | base, r1, r2 | 3 |
| F3:base+r1+r3 | base, r1, r3 | 3 |
| F3:base+r1+ej1 | base, r1, ej1 | 3 |
| F3:base+r1+ej2 | base, r1, ej2 | 3 |
| F3:base+r1+ej3 | base, r1, ej3 | 3 |
| F3:base+r2+r3 | base, r2, r3 | 3 |
| F3:base+r2+ej1 | base, r2, ej1 | 3 |
| F3:base+r2+ej2 | base, r2, ej2 | 3 |
| F3:base+r2+ej3 | base, r2, ej3 | 3 |
| F3:base+r3+ej1 | base, r3, ej1 | 3 |
| F3:base+r3+ej2 | base, r3, ej2 | 3 |
| F3:base+r3+ej3 | base, r3, ej3 | 3 |
| F3:base+ej1+ej2 | base, ej1, ej2 | 3 |
| F3:base+ej1+ej3 | base, ej1, ej3 | 3 |
| F3:base+ej2+ej3 | base, ej2, ej3 | 3 |
| F3:base+r1+r2+r3 | base, r1, r2, r3 | 4 |
| F3:base+r1+r2+ej1 | base, r1, r2, ej1 | 4 |
| F3:base+r1+r2+ej2 | base, r1, r2, ej2 | 4 |
| F3:base+r1+r2+ej3 | base, r1, r2, ej3 | 4 |
| F3:base+r1+r3+ej1 | base, r1, r3, ej1 | 4 |
| F3:base+r1+r3+ej2 | base, r1, r3, ej2 | 4 |
| F3:base+r1+r3+ej3 | base, r1, r3, ej3 | 4 |
| F3:base+r1+ej1+ej2 | base, r1, ej1, ej2 | 4 |
| F3:base+r1+ej1+ej3 | base, r1, ej1, ej3 | 4 |
| F3:base+r1+ej2+ej3 | base, r1, ej2, ej3 | 4 |
| F3:base+r2+r3+ej1 | base, r2, r3, ej1 | 4 |
| F3:base+r2+r3+ej2 | base, r2, r3, ej2 | 4 |
| F3:base+r2+r3+ej3 | base, r2, r3, ej3 | 4 |
| F3:base+r2+ej1+ej2 | base, r2, ej1, ej2 | 4 |
| F3:base+r2+ej1+ej3 | base, r2, ej1, ej3 | 4 |
| F3:base+r2+ej2+ej3 | base, r2, ej2, ej3 | 4 |
| F3:base+r3+ej1+ej2 | base, r3, ej1, ej2 | 4 |
| F3:base+r3+ej1+ej3 | base, r3, ej1, ej3 | 4 |
| F3:base+r3+ej2+ej3 | base, r3, ej2, ej3 | 4 |
| F3:base+ej1+ej2+ej3 | base, ej1, ej2, ej3 | 4 |
| F3:base+r1+r2+r3+ej1 | base, r1, r2, r3, ej1 | 5 |
| F3:base+r1+r2+r3+ej2 | base, r1, r2, r3, ej2 | 5 |
| F3:base+r1+r2+r3+ej3 | base, r1, r2, r3, ej3 | 5 |
| F3:base+r1+r2+ej1+ej2 | base, r1, r2, ej1, ej2 | 5 |
| F3:base+r1+r2+ej1+ej3 | base, r1, r2, ej1, ej3 | 5 |
| F3:base+r1+r2+ej2+ej3 | base, r1, r2, ej2, ej3 | 5 |
| F3:base+r1+r3+ej1+ej2 | base, r1, r3, ej1, ej2 | 5 |
| F3:base+r1+r3+ej1+ej3 | base, r1, r3, ej1, ej3 | 5 |
| F3:base+r1+r3+ej2+ej3 | base, r1, r3, ej2, ej3 | 5 |
| F3:base+r1+ej1+ej2+ej3 | base, r1, ej1, ej2, ej3 | 5 |
| F3:base+r2+r3+ej1+ej2 | base, r2, r3, ej1, ej2 | 5 |
| F3:base+r2+r3+ej1+ej3 | base, r2, r3, ej1, ej3 | 5 |
| F3:base+r2+r3+ej2+ej3 | base, r2, r3, ej2, ej3 | 5 |
| F3:base+r2+ej1+ej2+ej3 | base, r2, ej1, ej2, ej3 | 5 |
| F3:base+r3+ej1+ej2+ej3 | base, r3, ej1, ej2, ej3 | 5 |
| F3:base+r1+r2+r3+ej1+ej2 | base, r1, r2, r3, ej1, ej2 | 6 |
| F3:base+r1+r2+r3+ej1+ej3 | base, r1, r2, r3, ej1, ej3 | 6 |
| F3:base+r1+r2+r3+ej2+ej3 | base, r1, r2, r3, ej2, ej3 | 6 |
| F3:base+r1+r2+ej1+ej2+ej3 | base, r1, r2, ej1, ej2, ej3 | 6 |
| F3:base+r1+r3+ej1+ej2+ej3 | base, r1, r3, ej1, ej2, ej3 | 6 |
| F3:base+r2+r3+ej1+ej2+ej3 | base, r2, r3, ej1, ej2, ej3 | 6 |
| F3:base+r1+r2+r3+ej1+ej2+ej3 | base, r1, r2, r3, ej1, ej2, ej3 | 7 |

## Particiones y estabilidad de la elección

random.Random(seed).shuffle(sorted(dialogue_indices)); fold i = shuffled[i::fold_count]

| Fold | Diálogos de prueba | Turnos de prueba | Turnos t ≥ 2 |
| --- | --- | --- | --- |
| 1 | 45 | 157 | 112 |
| 2 | 45 | 151 | 106 |
| 3 | 45 | 156 | 111 |
| 4 | 45 | 158 | 113 |
| 5 | 45 | 158 | 113 |

| Familia | Políticas distintas | Máxima frecuencia en folds | Misma política en todos |
| --- | --- | --- | --- |
| F1 | 4 | 2 | false |
| F2 | 5 | 1 | false |
| F3 | 3 | 3 | false |
| F4 | 5 | 1 | false |

### F1

Mejor política en toda la muestra: `F1:ej3:anaphora:gt:0.5`; candidatos empatados en el máximo: 1.

| Política elegida | Folds |
| --- | --- |
| F1:ej1:anaphora:gt:0.5 | 1 |
| F1:ej3:anaphora:gt:0.5 | 1 |
| F1:ej3:schema_tables:le:3 | 1 |
| F1:ej3:turn:gt:2 | 2 |

| Fold | Política | ΔEX entrenamiento pp | Empatadas | Ganancias prueba t ≥ 2 | Pérdidas prueba t ≥ 2 | ΔEX prueba pp | Configuraciones / turno |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F1:ej3:turn:gt:2 | 1.5801 | 1 | 5 | 9 | -3.5714 | 1 |
| 2 | F1:ej3:turn:gt:2 | 1.5590 | 3 | 6 | 10 | -3.7736 | 1 |
| 3 | F1:ej1:anaphora:gt:0.5 | 1.3514 | 1 | 6 | 9 | -2.7027 | 1 |
| 4 | F1:ej3:anaphora:gt:0.5 | 0.9050 | 1 | 4 | 4 | 0.0000 | 1 |
| 5 | F1:ej3:schema_tables:le:3 | 0.4525 | 1 | 2 | 2 | 0.0000 | 1 |

### F2

Mejor política en toda la muestra: `F2:ej3:disagree:anaphora:gt:0.5`; candidatos empatados en el máximo: 2.

| Política elegida | Folds |
| --- | --- |
| F2:ej1:disagree:anaphora:gt:0.5 | 1 |
| F2:ej2:base_empty_or_error | 1 |
| F2:ej3:disagree:anaphora:gt:0.5 | 1 |
| F2:ej3:disagree:turn:gt:2 | 1 |
| F2:ej3:disagree:variant_sql_length:le:150 | 1 |

| Fold | Política | ΔEX entrenamiento pp | Empatadas | Ganancias prueba t ≥ 2 | Pérdidas prueba t ≥ 2 | ΔEX prueba pp | Configuraciones / turno |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F2:ej3:disagree:turn:gt:2 | 1.5801 | 1 | 5 | 9 | -3.5714 | 2 |
| 2 | F2:ej3:disagree:variant_sql_length:le:150 | 2.0045 | 2 | 6 | 11 | -4.7170 | 2 |
| 3 | F2:ej1:disagree:anaphora:gt:0.5 | 1.3514 | 1 | 6 | 9 | -2.7027 | 2 |
| 4 | F2:ej3:disagree:anaphora:gt:0.5 | 1.1312 | 1 | 4 | 4 | 0.0000 | 2 |
| 5 | F2:ej2:base_empty_or_error | 0.9050 | 3 | 0 | 0 | 0.0000 | 2 |

### F3

Mejor política en toda la muestra: `F3:base+ej1+ej3`; candidatos empatados en el máximo: 1.

| Política elegida | Folds |
| --- | --- |
| F3:base+ej1+ej3 | 3 |
| F3:base+ej2+ej3 | 1 |
| F3:base+r1+r2+ej1+ej2+ej3 | 1 |

| Fold | Política | ΔEX entrenamiento pp | Empatadas | Ganancias prueba t ≥ 2 | Pérdidas prueba t ≥ 2 | ΔEX prueba pp | Configuraciones / turno |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F3:base+r1+r2+ej1+ej2+ej3 | 2.4831 | 1 | 3 | 5 | -1.7857 | 6 |
| 2 | F3:base+ej1+ej3 | 3.5635 | 1 | 3 | 7 | -3.7736 | 3 |
| 3 | F3:base+ej1+ej3 | 2.4775 | 1 | 5 | 4 | 0.9009 | 3 |
| 4 | F3:base+ej1+ej3 | 2.0362 | 1 | 4 | 1 | 2.6549 | 3 |
| 5 | F3:base+ej2+ej3 | 1.1312 | 2 | 3 | 0 | 2.6549 | 3 |

### F4

Mejor política en toda la muestra: `F4:F1:ej1:anaphora:gt:0.5&F1:ej1:top_cosine:le:0.95`; candidatos empatados en el máximo: 19.

| Política elegida | Folds |
| --- | --- |
| F4:F1:ej1:anaphora:gt:0.5&F2:ej1:disagree:variant_escalated:le:0.5 | 1 |
| F4:F1:ej3:anaphora:gt:0.5&F2:ej3:disagree:base_sql_length:gt:100 | 1 |
| F4:F1:ej3:turn:gt:2&F2:ej3:disagree:change_fewer_conditions:le:0.5 | 1 |
| F4:F2:ej3:disagree:variant_sql_length:le:150&F2:ej3:disagree:change_fewer_conditions:le:0.5 | 1 |
| F4:F2:r3:disagree:base_sql_length:le:150&F2:r3:disagree:change_different_tables:gt:0.5 | 1 |

| Fold | Política | ΔEX entrenamiento pp | Empatadas | Ganancias prueba t ≥ 2 | Pérdidas prueba t ≥ 2 | ΔEX prueba pp | Configuraciones / turno |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | F4:F1:ej3:turn:gt:2&F2:ej3:disagree:change_fewer_conditions:le:0.5 | 2.4831 | 2 | 5 | 8 | -2.6786 | 2 |
| 2 | F4:F2:ej3:disagree:variant_sql_length:le:150&F2:ej3:disagree:change_fewer_conditions:le:0.5 | 2.8953 | 2 | 4 | 9 | -4.7170 | 2 |
| 3 | F4:F1:ej1:anaphora:gt:0.5&F2:ej1:disagree:variant_escalated:le:0.5 | 2.2523 | 2 | 4 | 6 | -1.8018 | 2 |
| 4 | F4:F1:ej3:anaphora:gt:0.5&F2:ej3:disagree:base_sql_length:gt:100 | 2.0362 | 2 | 4 | 4 | 0.0000 | 2 |
| 5 | F4:F2:r3:disagree:base_sql_length:le:150&F2:r3:disagree:change_different_tables:gt:0.5 | 1.1312 | 37 | 0 | 1 | -0.8850 | 2 |

## Variables y equivalencia de resultados

- **features_before**: turn y longitud por separación de espacios de la pregunta; CUE original sin cambios; tablas, columnas, número de items del estado y restricted desde la instantánea de base anterior a generar el SQL del turno. Solo top_cosine y cosine_gap proceden de la recuperación de la variante, disponible antes de su generación.
- **features_after**: Vacío: ejecución correcta sin filas. Error: execution.ok falso. Escalado: presencia de agentic.escalated. Se distinguen correction no nulo y reason=corrected. Parse status del SQL final: sqlglot reconoce una Query mediante sql_features de A. Longitud SQL: caracteres sin espacios exteriores. Cambios estructurales: mechanism de A, solo con SQL predichos.
- **missing**: Estado/restricción de ag y cosenos de configuraciones sin recuperación son null. Una recuperación vacía produce cosenos null; toda comparación de umbral con null devuelve falso. No se imputan valores ni se usa gold.
- **result_equality**: Igualdad de multiconjuntos de filas exitosas mediante JSON de cada fila ordenado: se ignora el orden de las filas, se conservan duplicados, orden de columnas y representación de tipos numéricos. No se usa gold para decidir orden ni equivalencia. Los fallos de distintos candidatos no coinciden. Resultados vacíos exitosos sí coinciden; sin metadatos de columnas no se distingue su aridad.
- **row_cap**: Las filas almacenadas se limitan a 100 por turno. La igualdad o desigualdad de resultados es aproximada cuando alguno alcanza ese límite; no se reejecuta SQL ni se completan resultados.
- **calls**: calls_per_turn cuenta configuraciones candidatas generadas: una en F1, dos en F2, tamaño del subconjunto en F3; en F4 depende de las condiciones. stored_llm_calls_per_turn suma las llamadas registradas de las configuraciones generadas, incluidas decisiones del módulo, escalados y correcciones. Son costes contrafactuales sobre registros existentes, no llamadas hechas por este análisis.
- **selection**: Se maximiza la diferencia de aciertos EX en t≥2 de los otros folds; su denominador es común a los candidatos. Se aplica la misma política elegida a turno 1 y todos los turnos de prueba. La puntuación agrupada contiene una única selección fuera de muestra para cada turno.
- **bootstrap**: PairedBootstrap importado; proporciones agregadas de turnos, remuestreo pareado por diálogo, con las decisiones fuera de muestra ya fijadas. Se publican intervalos percentiles y no se vuelve a seleccionar políticas dentro de cada remuestra.

Patrón CUE extraído de la asignación original sin importar ni ejecutar el análisis de diseño:

```text
\b(these|those|them|their|they|its|it|that|this|also|same|such|ones|each of|of them|among|above|previous|mentioned|listed|he|she|his|her)\b
```

| Run | Turnos que alcanzan el límite de filas |
| --- | --- |
| ag | 35 |
| base | 35 |
| ej1 | 36 |
| ej2 | 38 |
| ej3 | 35 |
| r1 | 35 |
| r2 | 39 |
| r3 | 35 |

### Resumen de variables: ag

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 780 | null | null | null | null |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 780 | null | null | null | null |
| before | schema_columns | 780 | 0 | 448 | 501.0000 | 786 | 538.7795 |
| before | schema_tables | 780 | 0 | 99 | 100.0000 | 100 | 99.7859 |
| before | state_size | 780 | 780 | null | null | null | null |
| before | top_cosine | 780 | 780 | null | null | null | null |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.1026 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0282 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0603 |
| after | escalated | 780 | 0 | false | 0.0000 | false | 0 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0141 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 103.0000 | 314 | 101.9231 |

### Resumen de variables: base

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 780 | null | null | null | null |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7103 |
| before | schema_columns | 780 | 0 | 7 | 29.0000 | 786 | 174.3103 |
| before | schema_tables | 780 | 0 | 3 | 5.0000 | 100 | 32.2872 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 19 | 3.3603 |
| before | top_cosine | 780 | 780 | null | null | null | null |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.0769 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0167 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0538 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.0936 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0064 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 96.0000 | 288 | 100.0333 |

### Resumen de variables: ej1

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 0 | 0.0000 | 0.0120 | 0.0988 | 0.0162 |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7051 |
| before | schema_columns | 780 | 0 | 7 | 28.5000 | 786 | 176.3013 |
| before | schema_tables | 780 | 0 | 3 | 5.0000 | 100 | 32.7256 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 18 | 3.3000 |
| before | top_cosine | 780 | 0 | 0.7487 | 0.8952 | 1.0000 | 0.8991 |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.0872 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0244 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0538 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.1038 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0115 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 93.5000 | 340 | 99.5128 |

### Resumen de variables: ej2

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 0 | 0.0000 | 0.0240 | 0.1191 | 0.0277 |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7000 |
| before | schema_columns | 780 | 0 | 7 | 29.0000 | 786 | 180.0013 |
| before | schema_tables | 780 | 0 | 3 | 6.0000 | 100 | 33.2705 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 18 | 3.2769 |
| before | top_cosine | 780 | 0 | 0.7487 | 0.8952 | 1.0000 | 0.8991 |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.0910 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0218 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0577 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.1090 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0128 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 93.0000 | 2528 | 101.2308 |

### Resumen de variables: ej3

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 0 | 0.0000 | 0.0113 | 0.0988 | 0.0147 |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7064 |
| before | schema_columns | 780 | 0 | 7 | 28.5000 | 786 | 175.6987 |
| before | schema_tables | 780 | 0 | 3 | 5.0000 | 100 | 32.6090 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 15 | 3.2718 |
| before | top_cosine | 780 | 0 | 0.7698 | 0.8832 | 1.0000 | 0.8838 |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.0846 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0256 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0538 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.0987 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0090 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 92.5000 | 358 | 97.8987 |

### Resumen de variables: r1

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 780 | null | null | null | null |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7103 |
| before | schema_columns | 780 | 0 | 7 | 29.0000 | 786 | 174.2551 |
| before | schema_tables | 780 | 0 | 3 | 5.0000 | 100 | 32.2795 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 20 | 3.3449 |
| before | top_cosine | 780 | 780 | null | null | null | null |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.0833 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0269 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0526 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.1013 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0064 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 91.5000 | 370 | 98.2038 |

### Resumen de variables: r2

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 780 | null | null | null | null |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7103 |
| before | schema_columns | 780 | 0 | 7 | 29.0000 | 786 | 174.1615 |
| before | schema_tables | 780 | 0 | 3 | 5.0000 | 100 | 32.2679 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 19 | 3.3064 |
| before | top_cosine | 780 | 780 | null | null | null | null |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.1282 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0462 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0449 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.2090 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0423 |
| after | parse_ok | 780 | 0 | false | 1.0000 | true | 0.9603 |
| after | sql_length | 780 | 0 | 18 | 98.5000 | 2857 | 165.0333 |

### Resumen de variables: r3

| Momento | Variable | n | Ausentes | Mínimo | Mediana | Máximo | Media |
| --- | --- | --- | --- | --- | --- | --- | --- |
| before | anaphora | 780 | 0 | false | 0.0000 | true | 0.4346 |
| before | cosine_gap | 780 | 780 | null | null | null | null |
| before | question_words | 780 | 0 | 3 | 8.0000 | 27 | 8.2346 |
| before | restricted | 780 | 0 | false | 1.0000 | true | 0.7103 |
| before | schema_columns | 780 | 0 | 7 | 29.0000 | 786 | 174.2487 |
| before | schema_tables | 780 | 0 | 3 | 5.0000 | 100 | 32.2769 |
| before | state_size | 780 | 0 | 0 | 3.0000 | 20 | 3.3538 |
| before | top_cosine | 780 | 780 | null | null | null | null |
| before | turn | 780 | 0 | 1 | 2.0000 | 5 | 2.2718 |
| after | correction_attempted | 780 | 0 | false | 0.0000 | true | 0.0795 |
| after | correction_selected | 780 | 0 | false | 0.0000 | true | 0.0256 |
| after | empty | 780 | 0 | false | 0.0000 | true | 0.0500 |
| after | escalated | 780 | 0 | false | 0.0000 | true | 0.1026 |
| after | execution_error | 780 | 0 | false | 0.0000 | true | 0.0051 |
| after | parse_ok | 780 | 0 | true | 1.0000 | true | 1 |
| after | sql_length | 780 | 0 | 18 | 89.0000 | 319 | 97.7641 |

## Referencias EX de las ejecuciones originales

### t ≥ 2

| Run | n | Aciertos | EX % | Ganancias frente a base | Pérdidas frente a base | ΔEX pp |
| --- | --- | --- | --- | --- | --- | --- |
| ag | 555 | 357 | 64.3243 | 23 | 32 | -1.6216 |
| base | 555 | 366 | 65.9459 | 0 | 0 | 0.0000 |
| ej1 | 555 | 353 | 63.6036 | 37 | 50 | -2.3423 |
| ej2 | 555 | 335 | 60.3604 | 35 | 66 | -5.5856 |
| ej3 | 555 | 358 | 64.5045 | 38 | 46 | -1.4414 |
| r1 | 555 | 344 | 61.9820 | 26 | 48 | -3.9640 |
| r2 | 555 | 281 | 50.6306 | 33 | 118 | -15.3153 |
| r3 | 555 | 345 | 62.1622 | 29 | 50 | -3.7838 |

### turno 1

| Run | n | Aciertos | EX % | Ganancias frente a base | Pérdidas frente a base | ΔEX pp |
| --- | --- | --- | --- | --- | --- | --- |
| ag | 225 | 179 | 79.5556 | 0 | 0 | 0.0000 |
| base | 225 | 179 | 79.5556 | 0 | 0 | 0.0000 |
| ej1 | 225 | 173 | 76.8889 | 8 | 14 | -2.6667 |
| ej2 | 225 | 172 | 76.4444 | 8 | 15 | -3.1111 |
| ej3 | 225 | 173 | 76.8889 | 8 | 14 | -2.6667 |
| r1 | 225 | 179 | 79.5556 | 0 | 0 | 0.0000 |
| r2 | 225 | 179 | 79.5556 | 0 | 0 | 0.0000 |
| r3 | 225 | 179 | 79.5556 | 0 | 0 | 0.0000 |

### todos

| Run | n | Aciertos | EX % | Ganancias frente a base | Pérdidas frente a base | ΔEX pp |
| --- | --- | --- | --- | --- | --- | --- |
| ag | 780 | 536 | 68.7179 | 23 | 32 | -1.1538 |
| base | 780 | 545 | 69.8718 | 0 | 0 | 0.0000 |
| ej1 | 780 | 526 | 67.4359 | 45 | 64 | -2.4359 |
| ej2 | 780 | 507 | 65.0000 | 43 | 81 | -4.8718 |
| ej3 | 780 | 531 | 68.0769 | 46 | 60 | -1.7949 |
| r1 | 780 | 523 | 67.0513 | 26 | 48 | -2.8205 |
| r2 | 780 | 460 | 58.9744 | 33 | 118 | -10.8974 |
| r3 | 780 | 524 | 67.1795 | 29 | 50 | -2.6923 |

## Comprobaciones

- disjoint_dialogue_folds: true.
- each_turn_scored_once_out_of_fold: true.
- feature_vectors_complete: true.
- fixed_grids_at_most_five_thresholds: true.
- pre_generation_uses_baseline_snapshot: true.
- runtime_projection_excludes_gold_ex_qm: true.
- same_780_keys: true.
- shared_pre_features_identical_across_variants: true.
- training_scores_match_direct_count: true.
- Contradicciones con los datos del handoff: 0.

## Límites

- Se mezclan turnos de ejecuciones con historiales predichos propios. No se regenera el historial que produciría una política combinada; la validación es offline y no demuestra el efecto en una ejecución nueva de esa política.
- La compuerta de 1018 diálogos detecta aproximadamente 2.749 pp según resultados/ejemplos/ajuste/potencia.json; ese valor procede del ajuste de ej3 y no es una potencia recalculada para estas políticas.
- Las filas almacenadas se limitan a 100 por turno. La igualdad o desigualdad de resultados es aproximada cuando alguno alcanza ese límite; no se reejecuta SQL ni se completan resultados.
- Igualdad de multiconjuntos de filas exitosas mediante JSON de cada fila ordenado: se ignora el orden de las filas, se conservan duplicados, orden de columnas y representación de tipos numéricos. No se usa gold para decidir orden ni equivalencia. Los fallos de distintos candidatos no coinciden. Resultados vacíos exitosos sí coinciden; sin metadatos de columnas no se distingue su aridad.
- Los folds separan diálogos, no bases de datos; este resultado no mide generalización a bases inéditas. La muestra de ajuste ya se utilizó para diseñar los módulos.
- Los intervalos remuestrean las predicciones fuera de muestra fijadas; no incorporan la variación de volver a elegir políticas ni corrigen comparaciones entre familias. El máximo dentro de muestra se informa para exponer el optimismo de la búsqueda.
- Se comprueba igualdad textual del SQL final solo en los turnos elegibles. No se ejecutan repeticiones de base; el control no mide otros contextos ni garantiza el comportamiento futuro del proveedor.
- calls_per_turn cuenta configuraciones candidatas generadas: una en F1, dos en F2, tamaño del subconjunto en F3; en F4 depende de las condiciones. stored_llm_calls_per_turn suma las llamadas registradas de las configuraciones generadas, incluidas decisiones del módulo, escalados y correcciones. Son costes contrafactuales sobre registros existentes, no llamadas hechas por este análisis.
