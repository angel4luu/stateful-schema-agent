# Análisis A: mapa conjunto de errores

Se informa un análisis exploratorio de resultados almacenados. La decisión corresponde a la autora.

| Ejecución | Identificador |
| --- | --- |
| ag | `20261202-175141_A-min_train_s2026` |
| base | `20261203-234615_A-min-estado-col_train_s2026` |
| ej1 | `20261209-104114_A-min-estado-col-ej1_train_s2026` |
| ej2 | `20261209-110803_A-min-estado-col-ej2_train_s2026` |
| ej3 | `20261209-114205_A-min-estado-col-ej3_train_s2026` |
| r1 | `20261209-002631_A-min-estado-col-r1_train_s2026` |
| r2 | `20261208-234111_A-min-estado-col-r2_train_s2026` |
| r3 | `20261209-015007_A-min-estado-col-r3_train_s2026` |

Se verifican 780 claves compartidas en 225 diálogos de SParC train. Huella de muestra: `99f65b186e83922a3f43c444b232402110423492ca635a38ab5741aff0db482b`.

## Definiciones y denominadores

- **A1**: Se elige el mayor saldo de ganancias−pérdidas objetivo en t≥2, con desempate por orden r1,r2,r3 o ej1,ej2,ej3. Pérdida objetivo: error objetivo en la variante. A1=(saldo>0) AND (pérdidas fuera del objetivo≤ganancias objetivo). Se informa también la elección por mayor EX y el criterio por cada variante.
- **A2**: Fracción de las pérdidas de cada variante compartidas con al menos otra variante de su MVP. No se fija umbral booleano porque el handoff no lo especifica.
- **categories**: clasificar(record, con_subesquema); para ganancias se clasifica el error anterior; para pérdidas, el posterior. Cada net_pp usa todos los turnos del estrato, no solo los errores de la categoría.
- **flow**: Escalado: presencia de agentic.escalated. Corrección intentada: correction no nulo; seleccionada: reason=corrected. Tokens: turn_input_tokens (todas las llamadas registradas, sin reintentos). Error final: execution.ok falso. Vacío final: execution.ok verdadero y rows vacío. Tasas sobre todos los turnos del estrato.
- **mechanisms**: Etiquetas no excluyentes, calculadas solo entre SQL predichos; otros es residual. Condiciones y SELECT se cuentan con componentes; para consultas compuestas se suman WHERE (AND aplanado) y SELECT del AST. HAVING y ON no cuentan como condiciones. Un aumento de nodos de agregación, GROUP BY o DISTINCT cuenta como añadido. Solo literales usa enmascarar, que elimina calificadores y alias; no implica identidad textual. SQL no analizable o ajeno a Query se cuenta en otros y se informa aparte.
- **new_target**: Error objetivo en variante y ausencia de error objetivo en base; incluye transiciones desde otro error y desde un acierto, informadas por separado.
- **null**: Denominador cero o suelo de ruido no disponible; no se imputa cero.
- **optional_fields**: escalated es un evento condicional y su ausencia significa que no hubo escalado; ag no usa state/restricted. No se imputan campos de módulos ausentes a configuraciones sin ese módulo.
- **oracle**: Selección con gold por turno entre resultados almacenados; no es una política ejecutable. Se añade el techo de las ocho salidas, incluido ag, para responder la pregunta general.
- **outcome**: Ganancia: EX base=0 y variante=1; pérdida: EX base=1 y variante=0. Referencia de estado: ag→base.
- **stability**: Siete ejecuciones Ag+E2. Los errores persistentes se atribuyen a la categoría de base; también se muestra su categoría en cada ejecución.
- **target**: MVP-4: overinherited OR underinherited, con el turno previo de la misma ejecución. MVP-5: selection_error. Ambas funciones restringen a errores en t≥2. Corregido significa EX=1, no solo cambio de categoría.

Bootstrap: 10000 remuestras, semilla 2026, nivel 0.95; unidad: diálogo; diferencia de proporciones agregadas de turnos; no promedio de porcentajes por diálogo.

## Criterios preestablecidos

Se elige el mayor saldo de ganancias−pérdidas objetivo en t≥2, con desempate por orden r1,r2,r3 o ej1,ej2,ej3. Pérdida objetivo: error objetivo en la variante. A1=(saldo>0) AND (pérdidas fuera del objetivo≤ganancias objetivo). Se informa también la elección por mayor EX y el criterio por cada variante.

| MVP | Variante | Ganancias objetivo | Pérdidas objetivo | Saldo objetivo | Pérdidas fuera | A1 | Mejor EX | A1 por mejor EX |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MVP-4 | r1 | 3 | 7 | -4 | 41 | false | r3 | false |
| MVP-5 | ej3 | 9 | 11 | -2 | 35 | false | ej3 | false |

Fracción de las pérdidas de cada variante compartidas con al menos otra variante de su MVP. No se fija umbral booleano porque el handoff no lo especifica.

| Variante | Pérdidas compartidas t ≥ 2 | Pérdidas t ≥ 2 | A2 % |
| --- | --- | --- | --- |
| ej1 | 43 | 50 | 86.0000 |
| ej2 | 41 | 66 | 62.1212 |
| ej3 | 32 | 46 | 69.5652 |
| r1 | 44 | 48 | 91.6667 |
| r2 | 37 | 118 | 31.3559 |
| r3 | 42 | 50 | 84.0000 |

## EX y efectos de flujo

### t ≥ 2

| Run | n | Aciertos | EX % | Escalados n / % | Corrección intentada n / % | Corrección elegida n / % | Tokens entrada / turno | Errores n / % | Vacíos n / % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 555 | 357 | 64.3243 | 0 / 0.0000 | 59 / 10.6306 | 11 / 1.9820 | 8778.6306 | 10 / 1.8018 | 38 / 6.8468 |
| base | 555 | 366 | 65.9459 | 52 / 9.3694 | 39 / 7.0270 | 2 / 0.3604 | 1999.2649 | 4 / 0.7207 | 33 / 5.9459 |
| ej1 | 555 | 353 | 63.6036 | 53 / 9.5495 | 40 / 7.2072 | 3 / 0.5405 | 2371.3369 | 6 / 1.0811 | 31 / 5.5856 |
| ej2 | 555 | 335 | 60.3604 | 58 / 10.4505 | 44 / 7.9279 | 5 / 0.9009 | 2897.3676 | 4 / 0.7207 | 35 / 6.3063 |
| ej3 | 555 | 358 | 64.5045 | 49 / 8.8288 | 38 / 6.8468 | 4 / 0.7207 | 2237.1676 | 4 / 0.7207 | 31 / 5.5856 |
| r1 | 555 | 344 | 61.9820 | 58 / 10.4505 | 44 / 7.9279 | 10 / 1.8018 | 2439.7081 | 4 / 0.7207 | 32 / 5.7658 |
| r2 | 555 | 281 | 50.6306 | 142 / 25.5856 | 79 / 14.2342 | 25 / 4.5045 | 4080.5405 | 32 / 5.7658 | 26 / 4.6847 |
| r3 | 555 | 345 | 62.1622 | 59 / 10.6306 | 41 / 7.3874 | 9 / 1.6216 | 2380.3171 | 3 / 0.5405 | 30 / 5.4054 |

### turno 1

| Run | n | Aciertos | EX % | Escalados n / % | Corrección intentada n / % | Corrección elegida n / % | Tokens entrada / turno | Errores n / % | Vacíos n / % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 225 | 179 | 79.5556 | 0 / 0.0000 | 21 / 9.3333 | 11 / 4.8889 | 8626.5067 | 1 / 0.4444 | 9 / 4.0000 |
| base | 225 | 179 | 79.5556 | 21 / 9.3333 | 21 / 9.3333 | 11 / 4.8889 | 9354.3600 | 1 / 0.4444 | 9 / 4.0000 |
| ej1 | 225 | 173 | 76.8889 | 28 / 12.4444 | 28 / 12.4444 | 16 / 7.1111 | 9961.2533 | 3 / 1.3333 | 11 / 4.8889 |
| ej2 | 225 | 172 | 76.4444 | 27 / 12.0000 | 27 / 12.0000 | 12 / 5.3333 | 9969.3467 | 6 / 2.6667 | 10 / 4.4444 |
| ej3 | 225 | 173 | 76.8889 | 28 / 12.4444 | 28 / 12.4444 | 16 / 7.1111 | 9961.2533 | 3 / 1.3333 | 11 / 4.8889 |
| r1 | 225 | 179 | 79.5556 | 21 / 9.3333 | 21 / 9.3333 | 11 / 4.8889 | 9354.3600 | 1 / 0.4444 | 9 / 4.0000 |
| r2 | 225 | 179 | 79.5556 | 21 / 9.3333 | 21 / 9.3333 | 11 / 4.8889 | 9354.3600 | 1 / 0.4444 | 9 / 4.0000 |
| r3 | 225 | 179 | 79.5556 | 21 / 9.3333 | 21 / 9.3333 | 11 / 4.8889 | 9354.3600 | 1 / 0.4444 | 9 / 4.0000 |

### todos

| Run | n | Aciertos | EX % | Escalados n / % | Corrección intentada n / % | Corrección elegida n / % | Tokens entrada / turno | Errores n / % | Vacíos n / % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ag | 780 | 536 | 68.7179 | 0 / 0.0000 | 80 / 10.2564 | 22 / 2.8205 | 8734.7487 | 11 / 1.4103 | 47 / 6.0256 |
| base | 780 | 545 | 69.8718 | 73 / 9.3590 | 60 / 7.6923 | 13 / 1.6667 | 4120.9269 | 5 / 0.6410 | 42 / 5.3846 |
| ej1 | 780 | 526 | 67.4359 | 81 / 10.3846 | 68 / 8.7179 | 19 / 2.4359 | 4560.7359 | 9 / 1.1538 | 42 / 5.3846 |
| ej2 | 780 | 507 | 65.0000 | 85 / 10.8974 | 71 / 9.1026 | 17 / 2.1795 | 4937.3615 | 10 / 1.2821 | 45 / 5.7692 |
| ej3 | 780 | 531 | 68.0769 | 77 / 9.8718 | 66 / 8.4615 | 20 / 2.5641 | 4465.2692 | 7 / 0.8974 | 42 / 5.3846 |
| r1 | 780 | 523 | 67.0513 | 79 / 10.1282 | 65 / 8.3333 | 21 / 2.6923 | 4434.3192 | 5 / 0.6410 | 41 / 5.2564 |
| r2 | 780 | 460 | 58.9744 | 163 / 20.8974 | 100 / 12.8205 | 36 / 4.6154 | 5601.8346 | 33 / 4.2308 | 35 / 4.4872 |
| r3 | 780 | 524 | 67.1795 | 80 / 10.2564 | 62 / 7.9487 | 20 / 2.5641 | 4392.0603 | 4 / 0.5128 | 39 / 5.0000 |

## Ganancias y pérdidas frente a base; referencia ag→base

### ej1: base → ej1

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 37 | 50 | -13 | -2.3423 |
| turno 1 | 225 | 8 | 14 | -6 | -2.6667 |
| todos | 780 | 45 | 64 | -19 | -2.4359 |
| turno 2 | 225 | 8 | 22 | -14 | -6.2222 |
| turno 3 | 225 | 20 | 20 | 0 | 0.0000 |
| t ≥ 4 | 105 | 9 | 8 | 1 | 0.9524 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 1 | 7 | -6 | -1.0811 |
| t ≥ 2 | condicion | 4 | 2 | 2 | 0.3604 |
| t ≥ 2 | distraccion | 11 | 6 | 5 | 0.9009 |
| t ≥ 2 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 2 | herencia | 4 | 6 | -2 | -0.3604 |
| t ≥ 2 | otros | 4 | 4 | 0 | 0.0000 |
| t ≥ 2 | seleccion | 11 | 16 | -5 | -0.9009 |
| t ≥ 2 | tabla_extra | 2 | 2 | 0 | 0.0000 |
| t ≥ 2 | tabla_faltante | 0 | 7 | -7 | -1.2613 |
| turno 1 | agrupacion_orden | 0 | 1 | -1 | -0.4444 |
| turno 1 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 1 | distraccion | 4 | 4 | 0 | 0.0000 |
| turno 1 | error | 0 | 0 | 0 | 0.0000 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 3 | 4 | -1 | -0.4444 |
| turno 1 | tabla_extra | 0 | 3 | -3 | -1.3333 |
| turno 1 | tabla_faltante | 1 | 2 | -1 | -0.4444 |
| todos | agrupacion_orden | 1 | 8 | -7 | -0.8974 |
| todos | condicion | 4 | 2 | 2 | 0.2564 |
| todos | distraccion | 15 | 10 | 5 | 0.6410 |
| todos | error | 0 | 0 | 0 | 0.0000 |
| todos | herencia | 4 | 6 | -2 | -0.2564 |
| todos | otros | 4 | 4 | 0 | 0.0000 |
| todos | seleccion | 14 | 20 | -6 | -0.7692 |
| todos | tabla_extra | 2 | 5 | -3 | -0.3846 |
| todos | tabla_faltante | 1 | 9 | -8 | -1.0256 |
| turno 2 | agrupacion_orden | 0 | 3 | -3 | -1.3333 |
| turno 2 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 2 | distraccion | 4 | 3 | 1 | 0.4444 |
| turno 2 | error | 0 | 0 | 0 | 0.0000 |
| turno 2 | herencia | 0 | 3 | -3 | -1.3333 |
| turno 2 | otros | 0 | 1 | -1 | -0.4444 |
| turno 2 | seleccion | 3 | 10 | -7 | -3.1111 |
| turno 2 | tabla_extra | 1 | 1 | 0 | 0.0000 |
| turno 2 | tabla_faltante | 0 | 1 | -1 | -0.4444 |
| turno 3 | agrupacion_orden | 0 | 3 | -3 | -1.3333 |
| turno 3 | condicion | 2 | 2 | 0 | 0.0000 |
| turno 3 | distraccion | 3 | 2 | 1 | 0.4444 |
| turno 3 | error | 0 | 0 | 0 | 0.0000 |
| turno 3 | herencia | 4 | 1 | 3 | 1.3333 |
| turno 3 | otros | 3 | 3 | 0 | 0.0000 |
| turno 3 | seleccion | 8 | 4 | 4 | 1.7778 |
| turno 3 | tabla_extra | 0 | 1 | -1 | -0.4444 |
| turno 3 | tabla_faltante | 0 | 4 | -4 | -1.7778 |
| t ≥ 4 | agrupacion_orden | 1 | 1 | 0 | 0.0000 |
| t ≥ 4 | condicion | 2 | 0 | 2 | 1.9048 |
| t ≥ 4 | distraccion | 4 | 1 | 3 | 2.8571 |
| t ≥ 4 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | herencia | 0 | 2 | -2 | -1.9048 |
| t ≥ 4 | otros | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | seleccion | 0 | 2 | -2 | -1.9048 |
| t ≥ 4 | tabla_extra | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | tabla_faltante | 0 | 2 | -2 | -1.9048 |

### ej2: base → ej2

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 35 | 66 | -31 | -5.5856 |
| turno 1 | 225 | 8 | 15 | -7 | -3.1111 |
| todos | 780 | 43 | 81 | -38 | -4.8718 |
| turno 2 | 225 | 8 | 29 | -21 | -9.3333 |
| turno 3 | 225 | 18 | 27 | -9 | -4.0000 |
| t ≥ 4 | 105 | 9 | 10 | -1 | -0.9524 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 2 | 8 | -6 | -1.0811 |
| t ≥ 2 | condicion | 4 | 4 | 0 | 0.0000 |
| t ≥ 2 | distraccion | 3 | 10 | -7 | -1.2613 |
| t ≥ 2 | error | 2 | 0 | 2 | 0.3604 |
| t ≥ 2 | herencia | 4 | 4 | 0 | 0.0000 |
| t ≥ 2 | otros | 5 | 5 | 0 | 0.0000 |
| t ≥ 2 | seleccion | 12 | 26 | -14 | -2.5225 |
| t ≥ 2 | tabla_extra | 2 | 3 | -1 | -0.1802 |
| t ≥ 2 | tabla_faltante | 1 | 6 | -5 | -0.9009 |
| turno 1 | agrupacion_orden | 0 | 1 | -1 | -0.4444 |
| turno 1 | condicion | 0 | 1 | -1 | -0.4444 |
| turno 1 | distraccion | 2 | 5 | -3 | -1.3333 |
| turno 1 | error | 0 | 1 | -1 | -0.4444 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 3 | 2 | 1 | 0.4444 |
| turno 1 | tabla_extra | 1 | 4 | -3 | -1.3333 |
| turno 1 | tabla_faltante | 2 | 1 | 1 | 0.4444 |
| todos | agrupacion_orden | 2 | 9 | -7 | -0.8974 |
| todos | condicion | 4 | 5 | -1 | -0.1282 |
| todos | distraccion | 5 | 15 | -10 | -1.2821 |
| todos | error | 2 | 1 | 1 | 0.1282 |
| todos | herencia | 4 | 4 | 0 | 0.0000 |
| todos | otros | 5 | 5 | 0 | 0.0000 |
| todos | seleccion | 15 | 28 | -13 | -1.6667 |
| todos | tabla_extra | 3 | 7 | -4 | -0.5128 |
| todos | tabla_faltante | 3 | 7 | -4 | -0.5128 |
| turno 2 | agrupacion_orden | 0 | 2 | -2 | -0.8889 |
| turno 2 | condicion | 0 | 1 | -1 | -0.4444 |
| turno 2 | distraccion | 1 | 4 | -3 | -1.3333 |
| turno 2 | error | 0 | 0 | 0 | 0.0000 |
| turno 2 | herencia | 0 | 2 | -2 | -0.8889 |
| turno 2 | otros | 1 | 1 | 0 | 0.0000 |
| turno 2 | seleccion | 5 | 15 | -10 | -4.4444 |
| turno 2 | tabla_extra | 0 | 1 | -1 | -0.4444 |
| turno 2 | tabla_faltante | 1 | 3 | -2 | -0.8889 |
| turno 3 | agrupacion_orden | 1 | 5 | -4 | -1.7778 |
| turno 3 | condicion | 3 | 2 | 1 | 0.4444 |
| turno 3 | distraccion | 0 | 4 | -4 | -1.7778 |
| turno 3 | error | 1 | 0 | 1 | 0.4444 |
| turno 3 | herencia | 3 | 0 | 3 | 1.3333 |
| turno 3 | otros | 2 | 4 | -2 | -0.8889 |
| turno 3 | seleccion | 7 | 9 | -2 | -0.8889 |
| turno 3 | tabla_extra | 1 | 2 | -1 | -0.4444 |
| turno 3 | tabla_faltante | 0 | 1 | -1 | -0.4444 |
| t ≥ 4 | agrupacion_orden | 1 | 1 | 0 | 0.0000 |
| t ≥ 4 | condicion | 1 | 1 | 0 | 0.0000 |
| t ≥ 4 | distraccion | 2 | 2 | 0 | 0.0000 |
| t ≥ 4 | error | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | herencia | 1 | 2 | -1 | -0.9524 |
| t ≥ 4 | otros | 2 | 0 | 2 | 1.9048 |
| t ≥ 4 | seleccion | 0 | 2 | -2 | -1.9048 |
| t ≥ 4 | tabla_extra | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | tabla_faltante | 0 | 2 | -2 | -1.9048 |

### ej3: base → ej3

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 38 | 46 | -8 | -1.4414 |
| turno 1 | 225 | 8 | 14 | -6 | -2.6667 |
| todos | 780 | 46 | 60 | -14 | -1.7949 |
| turno 2 | 225 | 7 | 18 | -11 | -4.8889 |
| turno 3 | 225 | 20 | 20 | 0 | 0.0000 |
| t ≥ 4 | 105 | 11 | 8 | 3 | 2.8571 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 1 | 6 | -5 | -0.9009 |
| t ≥ 2 | condicion | 5 | 4 | 1 | 0.1802 |
| t ≥ 2 | distraccion | 13 | 5 | 8 | 1.4414 |
| t ≥ 2 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 2 | herencia | 4 | 6 | -2 | -0.3604 |
| t ≥ 2 | otros | 4 | 2 | 2 | 0.3604 |
| t ≥ 2 | seleccion | 9 | 11 | -2 | -0.3604 |
| t ≥ 2 | tabla_extra | 2 | 3 | -1 | -0.1802 |
| t ≥ 2 | tabla_faltante | 0 | 9 | -9 | -1.6216 |
| turno 1 | agrupacion_orden | 0 | 1 | -1 | -0.4444 |
| turno 1 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 1 | distraccion | 4 | 4 | 0 | 0.0000 |
| turno 1 | error | 0 | 0 | 0 | 0.0000 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 3 | 4 | -1 | -0.4444 |
| turno 1 | tabla_extra | 0 | 3 | -3 | -1.3333 |
| turno 1 | tabla_faltante | 1 | 2 | -1 | -0.4444 |
| todos | agrupacion_orden | 1 | 7 | -6 | -0.7692 |
| todos | condicion | 5 | 4 | 1 | 0.1282 |
| todos | distraccion | 17 | 9 | 8 | 1.0256 |
| todos | error | 0 | 0 | 0 | 0.0000 |
| todos | herencia | 4 | 6 | -2 | -0.2564 |
| todos | otros | 4 | 2 | 2 | 0.2564 |
| todos | seleccion | 12 | 15 | -3 | -0.3846 |
| todos | tabla_extra | 2 | 6 | -4 | -0.5128 |
| todos | tabla_faltante | 1 | 11 | -10 | -1.2821 |
| turno 2 | agrupacion_orden | 0 | 3 | -3 | -1.3333 |
| turno 2 | condicion | 0 | 1 | -1 | -0.4444 |
| turno 2 | distraccion | 4 | 2 | 2 | 0.8889 |
| turno 2 | error | 0 | 0 | 0 | 0.0000 |
| turno 2 | herencia | 0 | 1 | -1 | -0.4444 |
| turno 2 | otros | 0 | 0 | 0 | 0.0000 |
| turno 2 | seleccion | 3 | 6 | -3 | -1.3333 |
| turno 2 | tabla_extra | 0 | 2 | -2 | -0.8889 |
| turno 2 | tabla_faltante | 0 | 3 | -3 | -1.3333 |
| turno 3 | agrupacion_orden | 1 | 2 | -1 | -0.4444 |
| turno 3 | condicion | 3 | 3 | 0 | 0.0000 |
| turno 3 | distraccion | 4 | 2 | 2 | 0.8889 |
| turno 3 | error | 0 | 0 | 0 | 0.0000 |
| turno 3 | herencia | 3 | 2 | 1 | 0.4444 |
| turno 3 | otros | 2 | 2 | 0 | 0.0000 |
| turno 3 | seleccion | 6 | 5 | 1 | 0.4444 |
| turno 3 | tabla_extra | 1 | 1 | 0 | 0.0000 |
| turno 3 | tabla_faltante | 0 | 3 | -3 | -1.3333 |
| t ≥ 4 | agrupacion_orden | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | condicion | 2 | 0 | 2 | 1.9048 |
| t ≥ 4 | distraccion | 5 | 1 | 4 | 3.8095 |
| t ≥ 4 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | herencia | 1 | 3 | -2 | -1.9048 |
| t ≥ 4 | otros | 2 | 0 | 2 | 1.9048 |
| t ≥ 4 | seleccion | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | tabla_extra | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | tabla_faltante | 0 | 3 | -3 | -2.8571 |

### r1: base → r1

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 26 | 48 | -22 | -3.9640 |
| turno 1 | 225 | 0 | 0 | 0 | 0.0000 |
| todos | 780 | 26 | 48 | -22 | -2.8205 |
| turno 2 | 225 | 5 | 18 | -13 | -5.7778 |
| turno 3 | 225 | 13 | 23 | -10 | -4.4444 |
| t ≥ 4 | 105 | 8 | 7 | 1 | 0.9524 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 1 | 4 | -3 | -0.5405 |
| t ≥ 2 | condicion | 5 | 3 | 2 | 0.3604 |
| t ≥ 2 | distraccion | 1 | 2 | -1 | -0.1802 |
| t ≥ 2 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 2 | herencia | 2 | 3 | -1 | -0.1802 |
| t ≥ 2 | otros | 2 | 4 | -2 | -0.3604 |
| t ≥ 2 | seleccion | 13 | 26 | -13 | -2.3423 |
| t ≥ 2 | tabla_extra | 1 | 2 | -1 | -0.1802 |
| t ≥ 2 | tabla_faltante | 1 | 4 | -3 | -0.5405 |
| turno 1 | agrupacion_orden | 0 | 0 | 0 | 0.0000 |
| turno 1 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 1 | distraccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | error | 0 | 0 | 0 | 0.0000 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_faltante | 0 | 0 | 0 | 0.0000 |
| todos | agrupacion_orden | 1 | 4 | -3 | -0.3846 |
| todos | condicion | 5 | 3 | 2 | 0.2564 |
| todos | distraccion | 1 | 2 | -1 | -0.1282 |
| todos | error | 0 | 0 | 0 | 0.0000 |
| todos | herencia | 2 | 3 | -1 | -0.1282 |
| todos | otros | 2 | 4 | -2 | -0.2564 |
| todos | seleccion | 13 | 26 | -13 | -1.6667 |
| todos | tabla_extra | 1 | 2 | -1 | -0.1282 |
| todos | tabla_faltante | 1 | 4 | -3 | -0.3846 |
| turno 2 | agrupacion_orden | 0 | 2 | -2 | -0.8889 |
| turno 2 | condicion | 0 | 2 | -2 | -0.8889 |
| turno 2 | distraccion | 0 | 1 | -1 | -0.4444 |
| turno 2 | error | 0 | 0 | 0 | 0.0000 |
| turno 2 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 2 | otros | 0 | 1 | -1 | -0.4444 |
| turno 2 | seleccion | 5 | 10 | -5 | -2.2222 |
| turno 2 | tabla_extra | 0 | 1 | -1 | -0.4444 |
| turno 2 | tabla_faltante | 0 | 1 | -1 | -0.4444 |
| turno 3 | agrupacion_orden | 1 | 1 | 0 | 0.0000 |
| turno 3 | condicion | 1 | 1 | 0 | 0.0000 |
| turno 3 | distraccion | 1 | 1 | 0 | 0.0000 |
| turno 3 | error | 0 | 0 | 0 | 0.0000 |
| turno 3 | herencia | 2 | 1 | 1 | 0.4444 |
| turno 3 | otros | 0 | 3 | -3 | -1.3333 |
| turno 3 | seleccion | 7 | 14 | -7 | -3.1111 |
| turno 3 | tabla_extra | 0 | 1 | -1 | -0.4444 |
| turno 3 | tabla_faltante | 1 | 1 | 0 | 0.0000 |
| t ≥ 4 | agrupacion_orden | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | condicion | 4 | 0 | 4 | 3.8095 |
| t ≥ 4 | distraccion | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | herencia | 0 | 2 | -2 | -1.9048 |
| t ≥ 4 | otros | 2 | 0 | 2 | 1.9048 |
| t ≥ 4 | seleccion | 1 | 2 | -1 | -0.9524 |
| t ≥ 4 | tabla_extra | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | tabla_faltante | 0 | 2 | -2 | -1.9048 |

### r2: base → r2

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 33 | 118 | -85 | -15.3153 |
| turno 1 | 225 | 0 | 0 | 0 | 0.0000 |
| todos | 780 | 33 | 118 | -85 | -10.8974 |
| turno 2 | 225 | 14 | 41 | -27 | -12.0000 |
| turno 3 | 225 | 14 | 55 | -41 | -18.2222 |
| t ≥ 4 | 105 | 5 | 22 | -17 | -16.1905 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 1 | 4 | -3 | -0.5405 |
| t ≥ 2 | condicion | 3 | 3 | 0 | 0.0000 |
| t ≥ 2 | distraccion | 4 | 5 | -1 | -0.1802 |
| t ≥ 2 | error | 1 | 19 | -18 | -3.2432 |
| t ≥ 2 | herencia | 4 | 9 | -5 | -0.9009 |
| t ≥ 2 | otros | 1 | 4 | -3 | -0.5405 |
| t ≥ 2 | seleccion | 16 | 67 | -51 | -9.1892 |
| t ≥ 2 | tabla_extra | 1 | 1 | 0 | 0.0000 |
| t ≥ 2 | tabla_faltante | 2 | 6 | -4 | -0.7207 |
| turno 1 | agrupacion_orden | 0 | 0 | 0 | 0.0000 |
| turno 1 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 1 | distraccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | error | 0 | 0 | 0 | 0.0000 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_faltante | 0 | 0 | 0 | 0.0000 |
| todos | agrupacion_orden | 1 | 4 | -3 | -0.3846 |
| todos | condicion | 3 | 3 | 0 | 0.0000 |
| todos | distraccion | 4 | 5 | -1 | -0.1282 |
| todos | error | 1 | 19 | -18 | -2.3077 |
| todos | herencia | 4 | 9 | -5 | -0.6410 |
| todos | otros | 1 | 4 | -3 | -0.3846 |
| todos | seleccion | 16 | 67 | -51 | -6.5385 |
| todos | tabla_extra | 1 | 1 | 0 | 0.0000 |
| todos | tabla_faltante | 2 | 6 | -4 | -0.5128 |
| turno 2 | agrupacion_orden | 0 | 1 | -1 | -0.4444 |
| turno 2 | condicion | 0 | 2 | -2 | -0.8889 |
| turno 2 | distraccion | 1 | 0 | 1 | 0.4444 |
| turno 2 | error | 0 | 8 | -8 | -3.5556 |
| turno 2 | herencia | 1 | 2 | -1 | -0.4444 |
| turno 2 | otros | 1 | 1 | 0 | 0.0000 |
| turno 2 | seleccion | 9 | 25 | -16 | -7.1111 |
| turno 2 | tabla_extra | 1 | 0 | 1 | 0.4444 |
| turno 2 | tabla_faltante | 1 | 2 | -1 | -0.4444 |
| turno 3 | agrupacion_orden | 1 | 2 | -1 | -0.4444 |
| turno 3 | condicion | 1 | 1 | 0 | 0.0000 |
| turno 3 | distraccion | 2 | 4 | -2 | -0.8889 |
| turno 3 | error | 0 | 8 | -8 | -3.5556 |
| turno 3 | herencia | 3 | 6 | -3 | -1.3333 |
| turno 3 | otros | 0 | 2 | -2 | -0.8889 |
| turno 3 | seleccion | 7 | 29 | -22 | -9.7778 |
| turno 3 | tabla_extra | 0 | 1 | -1 | -0.4444 |
| turno 3 | tabla_faltante | 0 | 2 | -2 | -0.8889 |
| t ≥ 4 | agrupacion_orden | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | condicion | 2 | 0 | 2 | 1.9048 |
| t ≥ 4 | distraccion | 1 | 1 | 0 | 0.0000 |
| t ≥ 4 | error | 1 | 3 | -2 | -1.9048 |
| t ≥ 4 | herencia | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | otros | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | seleccion | 0 | 13 | -13 | -12.3810 |
| t ≥ 4 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | tabla_faltante | 1 | 2 | -1 | -0.9524 |

### r3: base → r3

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 29 | 50 | -21 | -3.7838 |
| turno 1 | 225 | 0 | 0 | 0 | 0.0000 |
| todos | 780 | 29 | 50 | -21 | -2.6923 |
| turno 2 | 225 | 6 | 16 | -10 | -4.4444 |
| turno 3 | 225 | 15 | 24 | -9 | -4.0000 |
| t ≥ 4 | 105 | 8 | 10 | -2 | -1.9048 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 0 | 4 | -4 | -0.7207 |
| t ≥ 2 | condicion | 5 | 5 | 0 | 0.0000 |
| t ≥ 2 | distraccion | 1 | 1 | 0 | 0.0000 |
| t ≥ 2 | error | 1 | 0 | 1 | 0.1802 |
| t ≥ 2 | herencia | 3 | 4 | -1 | -0.1802 |
| t ≥ 2 | otros | 2 | 2 | 0 | 0.0000 |
| t ≥ 2 | seleccion | 14 | 25 | -11 | -1.9820 |
| t ≥ 2 | tabla_extra | 1 | 1 | 0 | 0.0000 |
| t ≥ 2 | tabla_faltante | 2 | 8 | -6 | -1.0811 |
| turno 1 | agrupacion_orden | 0 | 0 | 0 | 0.0000 |
| turno 1 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 1 | distraccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | error | 0 | 0 | 0 | 0.0000 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_faltante | 0 | 0 | 0 | 0.0000 |
| todos | agrupacion_orden | 0 | 4 | -4 | -0.5128 |
| todos | condicion | 5 | 5 | 0 | 0.0000 |
| todos | distraccion | 1 | 1 | 0 | 0.0000 |
| todos | error | 1 | 0 | 1 | 0.1282 |
| todos | herencia | 3 | 4 | -1 | -0.1282 |
| todos | otros | 2 | 2 | 0 | 0.0000 |
| todos | seleccion | 14 | 25 | -11 | -1.4103 |
| todos | tabla_extra | 1 | 1 | 0 | 0.0000 |
| todos | tabla_faltante | 2 | 8 | -6 | -0.7692 |
| turno 2 | agrupacion_orden | 0 | 2 | -2 | -0.8889 |
| turno 2 | condicion | 0 | 2 | -2 | -0.8889 |
| turno 2 | distraccion | 0 | 0 | 0 | 0.0000 |
| turno 2 | error | 0 | 0 | 0 | 0.0000 |
| turno 2 | herencia | 1 | 1 | 0 | 0.0000 |
| turno 2 | otros | 0 | 0 | 0 | 0.0000 |
| turno 2 | seleccion | 5 | 9 | -4 | -1.7778 |
| turno 2 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| turno 2 | tabla_faltante | 0 | 2 | -2 | -0.8889 |
| turno 3 | agrupacion_orden | 0 | 1 | -1 | -0.4444 |
| turno 3 | condicion | 2 | 3 | -1 | -0.4444 |
| turno 3 | distraccion | 1 | 1 | 0 | 0.0000 |
| turno 3 | error | 0 | 0 | 0 | 0.0000 |
| turno 3 | herencia | 2 | 1 | 1 | 0.4444 |
| turno 3 | otros | 1 | 2 | -1 | -0.4444 |
| turno 3 | seleccion | 8 | 11 | -3 | -1.3333 |
| turno 3 | tabla_extra | 0 | 1 | -1 | -0.4444 |
| turno 3 | tabla_faltante | 1 | 4 | -3 | -1.3333 |
| t ≥ 4 | agrupacion_orden | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | condicion | 3 | 0 | 3 | 2.8571 |
| t ≥ 4 | distraccion | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | error | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | herencia | 0 | 2 | -2 | -1.9048 |
| t ≥ 4 | otros | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | seleccion | 1 | 5 | -4 | -3.8095 |
| t ≥ 4 | tabla_extra | 1 | 0 | 1 | 0.9524 |
| t ≥ 4 | tabla_faltante | 1 | 2 | -1 | -0.9524 |

### state_vs_ag: ag → base

| Estrato | n | Ganancias | Pérdidas | Saldo | ΔEX pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 32 | 23 | 9 | 1.6216 |
| turno 1 | 225 | 0 | 0 | 0 | 0.0000 |
| todos | 780 | 32 | 23 | 9 | 1.1538 |
| turno 2 | 225 | 10 | 6 | 4 | 1.7778 |
| turno 3 | 225 | 18 | 12 | 6 | 2.6667 |
| t ≥ 4 | 105 | 4 | 5 | -1 | -0.9524 |

| Estrato | Categoría principal | Ganancias | Pérdidas | Saldo | Aporte neto pp |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | agrupacion_orden | 1 | 1 | 0 | 0.0000 |
| t ≥ 2 | condicion | 3 | 2 | 1 | 0.1802 |
| t ≥ 2 | distraccion | 0 | 1 | -1 | -0.1802 |
| t ≥ 2 | error | 3 | 0 | 3 | 0.5405 |
| t ≥ 2 | herencia | 2 | 2 | 0 | 0.0000 |
| t ≥ 2 | otros | 1 | 3 | -2 | -0.3604 |
| t ≥ 2 | seleccion | 12 | 12 | 0 | 0.0000 |
| t ≥ 2 | tabla_extra | 2 | 1 | 1 | 0.1802 |
| t ≥ 2 | tabla_faltante | 8 | 1 | 7 | 1.2613 |
| turno 1 | agrupacion_orden | 0 | 0 | 0 | 0.0000 |
| turno 1 | condicion | 0 | 0 | 0 | 0.0000 |
| turno 1 | distraccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | error | 0 | 0 | 0 | 0.0000 |
| turno 1 | herencia | 0 | 0 | 0 | 0.0000 |
| turno 1 | otros | 0 | 0 | 0 | 0.0000 |
| turno 1 | seleccion | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| turno 1 | tabla_faltante | 0 | 0 | 0 | 0.0000 |
| todos | agrupacion_orden | 1 | 1 | 0 | 0.0000 |
| todos | condicion | 3 | 2 | 1 | 0.1282 |
| todos | distraccion | 0 | 1 | -1 | -0.1282 |
| todos | error | 3 | 0 | 3 | 0.3846 |
| todos | herencia | 2 | 2 | 0 | 0.0000 |
| todos | otros | 1 | 3 | -2 | -0.2564 |
| todos | seleccion | 12 | 12 | 0 | 0.0000 |
| todos | tabla_extra | 2 | 1 | 1 | 0.1282 |
| todos | tabla_faltante | 8 | 1 | 7 | 0.8974 |
| turno 2 | agrupacion_orden | 1 | 0 | 1 | 0.4444 |
| turno 2 | condicion | 1 | 0 | 1 | 0.4444 |
| turno 2 | distraccion | 0 | 0 | 0 | 0.0000 |
| turno 2 | error | 1 | 0 | 1 | 0.4444 |
| turno 2 | herencia | 1 | 0 | 1 | 0.4444 |
| turno 2 | otros | 0 | 1 | -1 | -0.4444 |
| turno 2 | seleccion | 3 | 5 | -2 | -0.8889 |
| turno 2 | tabla_extra | 0 | 0 | 0 | 0.0000 |
| turno 2 | tabla_faltante | 3 | 0 | 3 | 1.3333 |
| turno 3 | agrupacion_orden | 0 | 1 | -1 | -0.4444 |
| turno 3 | condicion | 2 | 1 | 1 | 0.4444 |
| turno 3 | distraccion | 0 | 1 | -1 | -0.4444 |
| turno 3 | error | 2 | 0 | 2 | 0.8889 |
| turno 3 | herencia | 1 | 2 | -1 | -0.4444 |
| turno 3 | otros | 1 | 1 | 0 | 0.0000 |
| turno 3 | seleccion | 8 | 6 | 2 | 0.8889 |
| turno 3 | tabla_extra | 2 | 0 | 2 | 0.8889 |
| turno 3 | tabla_faltante | 2 | 0 | 2 | 0.8889 |
| t ≥ 4 | agrupacion_orden | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | condicion | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | distraccion | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | error | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | herencia | 0 | 0 | 0 | 0.0000 |
| t ≥ 4 | otros | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | seleccion | 1 | 1 | 0 | 0.0000 |
| t ≥ 4 | tabla_extra | 0 | 1 | -1 | -0.9524 |
| t ≥ 4 | tabla_faltante | 3 | 1 | 2 | 1.9048 |

## Acierto del objetivo

### t ≥ 2

| Variante | Errores objetivo base | Corregidos n / % | Aciertos base | Rotos n / % | Nuevos objetivo | Desde acierto | Desde otro error | Objetivo desaparece, EX sigue 0 | A1 variante |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ej1 | 77 | 11 / 14.2857 | 366 | 50 / 13.6612 | 27 | 16 | 11 | 11 | false |
| ej2 | 77 | 12 / 15.5844 | 366 | 66 / 18.0328 | 39 | 26 | 13 | 17 | false |
| ej3 | 77 | 9 / 11.6883 | 366 | 46 / 12.5683 | 25 | 11 | 14 | 11 | false |
| r1 | 63 | 3 / 4.7619 | 366 | 48 / 13.1148 | 9 | 7 | 2 | 8 | false |
| r2 | 63 | 9 / 14.2857 | 366 | 118 / 32.2404 | 27 | 21 | 6 | 13 | false |
| r3 | 63 | 4 / 6.3492 | 366 | 50 / 13.6612 | 13 | 11 | 2 | 8 | false |

### turno 1

| Variante | Errores objetivo base | Corregidos n / % | Aciertos base | Rotos n / % | Nuevos objetivo | Desde acierto | Desde otro error | Objetivo desaparece, EX sigue 0 | A1 variante |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ej1 | 0 | 0 / null | 179 | 14 / 7.8212 | 0 | 0 | 0 | 0 | false |
| ej2 | 0 | 0 / null | 179 | 15 / 8.3799 | 0 | 0 | 0 | 0 | false |
| ej3 | 0 | 0 / null | 179 | 14 / 7.8212 | 0 | 0 | 0 | 0 | false |
| r1 | 0 | 0 / null | 179 | 0 / 0.0000 | 0 | 0 | 0 | 0 | false |
| r2 | 0 | 0 / null | 179 | 0 / 0.0000 | 0 | 0 | 0 | 0 | false |
| r3 | 0 | 0 / null | 179 | 0 / 0.0000 | 0 | 0 | 0 | 0 | false |

### todos

| Variante | Errores objetivo base | Corregidos n / % | Aciertos base | Rotos n / % | Nuevos objetivo | Desde acierto | Desde otro error | Objetivo desaparece, EX sigue 0 | A1 variante |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ej1 | 77 | 11 / 14.2857 | 545 | 64 / 11.7431 | 27 | 16 | 11 | 11 | false |
| ej2 | 77 | 12 / 15.5844 | 545 | 81 / 14.8624 | 39 | 26 | 13 | 17 | false |
| ej3 | 77 | 9 / 11.6883 | 545 | 60 / 11.0092 | 25 | 11 | 14 | 11 | false |
| r1 | 63 | 3 / 4.7619 | 545 | 48 / 8.8073 | 9 | 7 | 2 | 8 | false |
| r2 | 63 | 9 / 14.2857 | 545 | 118 / 21.6514 | 27 | 21 | 6 | 13 | false |
| r3 | 63 | 4 / 6.3492 | 545 | 50 / 9.1743 | 13 | 11 | 2 | 8 | false |

## Solapamiento dentro y entre MVP

### t ≥ 2

| MVP | Resultado | Solo una variante | Exactamente dos | Las tres | Unión |
| --- | --- | --- | --- | --- | --- |
| MVP-4 | ganancias | 23 | 19 | 9 | 51 |
| MVP-4 | pérdidas | 93 | 21 | 27 | 141 |
| MVP-5 | ganancias | 19 | 23 | 15 | 57 |
| MVP-5 | pérdidas | 46 | 25 | 22 | 93 |

| Resultado | Ambos MVP | Solo MVP-4 | Solo MVP-5 | Unión |
| --- | --- | --- | --- | --- |
| pérdidas | 60 | 81 | 33 | 174 |
| ganancias | 26 | 25 | 31 | 82 |

| Variante | Pérdidas compartidas | Pérdidas | A2 % |
| --- | --- | --- | --- |
| r1 | 44 | 48 | 91.6667 |
| r2 | 37 | 118 | 31.3559 |
| r3 | 42 | 50 | 84.0000 |
| ej1 | 43 | 50 | 86.0000 |
| ej2 | 41 | 66 | 62.1212 |
| ej3 | 32 | 46 | 69.5652 |

### turno 1

| MVP | Resultado | Solo una variante | Exactamente dos | Las tres | Unión |
| --- | --- | --- | --- | --- | --- |
| MVP-4 | ganancias | 0 | 0 | 0 | 0 |
| MVP-4 | pérdidas | 0 | 0 | 0 | 0 |
| MVP-5 | ganancias | 4 | 4 | 4 | 12 |
| MVP-5 | pérdidas | 5 | 4 | 10 | 19 |

| Resultado | Ambos MVP | Solo MVP-4 | Solo MVP-5 | Unión |
| --- | --- | --- | --- | --- |
| pérdidas | 0 | 0 | 19 | 19 |
| ganancias | 0 | 0 | 12 | 12 |

| Variante | Pérdidas compartidas | Pérdidas | A2 % |
| --- | --- | --- | --- |
| r1 | 0 | 0 | null |
| r2 | 0 | 0 | null |
| r3 | 0 | 0 | null |
| ej1 | 14 | 14 | 100.0000 |
| ej2 | 10 | 15 | 66.6667 |
| ej3 | 14 | 14 | 100.0000 |

### todos

| MVP | Resultado | Solo una variante | Exactamente dos | Las tres | Unión |
| --- | --- | --- | --- | --- | --- |
| MVP-4 | ganancias | 23 | 19 | 9 | 51 |
| MVP-4 | pérdidas | 93 | 21 | 27 | 141 |
| MVP-5 | ganancias | 23 | 27 | 19 | 69 |
| MVP-5 | pérdidas | 51 | 29 | 32 | 112 |

| Resultado | Ambos MVP | Solo MVP-4 | Solo MVP-5 | Unión |
| --- | --- | --- | --- | --- |
| pérdidas | 60 | 81 | 52 | 193 |
| ganancias | 26 | 25 | 43 | 94 |

| Variante | Pérdidas compartidas | Pérdidas | A2 % |
| --- | --- | --- | --- |
| r1 | 44 | 48 | 91.6667 |
| r2 | 37 | 118 | 31.3559 |
| r3 | 42 | 50 | 84.0000 |
| ej1 | 57 | 64 | 89.0625 |
| ej2 | 51 | 81 | 62.9630 |
| ej3 | 46 | 60 | 76.6667 |

## Estabilidad en las siete ejecuciones Ag+E2

| Estrato | n | Siempre correcto | Siempre incorrecto | Mixto | Errores persistentes con categoría idéntica |
| --- | --- | --- | --- | --- | --- |
| t ≥ 2 | 555 | 192 | 107 | 256 | 47 |
| turno 1 | 225 | 160 | 34 | 31 | 24 |
| todos | 780 | 352 | 141 | 287 | 71 |

### t ≥ 2

| Aciertos de siete en turnos mixtos | Turnos |
| --- | --- |
| 1 | 35 |
| 2 | 30 |
| 3 | 36 |
| 4 | 24 |
| 5 | 47 |
| 6 | 84 |

| Categoría del error persistente | base | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| error | 2 | 1 | 8 | 1 | 3 | 3 | 2 |
| distraccion | 10 | 10 | 9 | 10 | 9 | 8 | 8 |
| herencia | 19 | 17 | 20 | 19 | 19 | 21 | 17 |
| tabla_faltante | 7 | 4 | 5 | 7 | 7 | 6 | 7 |
| tabla_extra | 2 | 3 | 3 | 4 | 3 | 0 | 1 |
| seleccion | 46 | 49 | 47 | 44 | 43 | 44 | 49 |
| condicion | 4 | 7 | 2 | 7 | 6 | 6 | 6 |
| agrupacion_orden | 10 | 11 | 9 | 11 | 11 | 12 | 11 |
| otros | 7 | 5 | 4 | 4 | 6 | 7 | 6 |

### turno 1

| Aciertos de siete en turnos mixtos | Turnos |
| --- | --- |
| 1 | 4 |
| 2 | 4 |
| 3 | 4 |
| 4 | 10 |
| 5 | 4 |
| 6 | 5 |

| Categoría del error persistente | base | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| error | 1 | 1 | 1 | 1 | 3 | 5 | 3 |
| distraccion | 9 | 9 | 9 | 9 | 8 | 7 | 8 |
| herencia | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| tabla_faltante | 2 | 2 | 2 | 2 | 1 | 0 | 1 |
| tabla_extra | 8 | 8 | 8 | 8 | 6 | 7 | 6 |
| seleccion | 7 | 7 | 7 | 7 | 9 | 8 | 9 |
| condicion | 2 | 2 | 2 | 2 | 3 | 3 | 3 |
| agrupacion_orden | 3 | 3 | 3 | 3 | 2 | 2 | 2 |
| otros | 2 | 2 | 2 | 2 | 2 | 2 | 2 |

### todos

| Aciertos de siete en turnos mixtos | Turnos |
| --- | --- |
| 1 | 39 |
| 2 | 34 |
| 3 | 40 |
| 4 | 34 |
| 5 | 51 |
| 6 | 89 |

| Categoría del error persistente | base | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| error | 3 | 2 | 9 | 2 | 6 | 8 | 5 |
| distraccion | 19 | 19 | 18 | 19 | 17 | 15 | 16 |
| herencia | 19 | 17 | 20 | 19 | 19 | 21 | 17 |
| tabla_faltante | 9 | 6 | 7 | 9 | 8 | 6 | 8 |
| tabla_extra | 10 | 11 | 11 | 12 | 9 | 7 | 7 |
| seleccion | 53 | 56 | 54 | 51 | 52 | 52 | 58 |
| condicion | 6 | 9 | 4 | 9 | 9 | 9 | 9 |
| agrupacion_orden | 13 | 14 | 12 | 14 | 13 | 14 | 13 |
| otros | 9 | 7 | 6 | 6 | 8 | 9 | 8 |

## Techos con gold e intervalos pareados frente a base

### t ≥ 2

| Conjunto | EX % | Errores base recuperados | % de errores base | Errores restantes | ΔEX pp | IC inferior | IC superior | Diálogos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_eight_with_ag | 80.9009 | 83 | 43.9153 | 106 | 14.9550 | 11.5863 | 18.5586 | 225 |
| all_seven | 80.7207 | 82 | 43.3862 | 107 | 14.7748 | 11.4489 | 18.3124 | 225 |
| base_plus_ej1 | 72.6126 | 37 | 19.5767 | 152 | 6.6667 | 4.4090 | 9.2898 | 225 |
| base_plus_ej2 | 72.2523 | 35 | 18.5185 | 154 | 6.3063 | 4.2179 | 8.5456 | 225 |
| base_plus_ej3 | 72.7928 | 38 | 20.1058 | 151 | 6.8468 | 4.4484 | 9.6155 | 225 |
| base_plus_mvp4 | 75.1351 | 51 | 26.9841 | 138 | 9.1892 | 6.5814 | 12.0287 | 225 |
| base_plus_mvp5 | 76.2162 | 57 | 30.1587 | 132 | 10.2703 | 7.4816 | 13.3929 | 225 |
| base_plus_r1 | 70.6306 | 26 | 13.7566 | 163 | 4.6847 | 2.9144 | 6.5574 | 225 |
| base_plus_r2 | 71.8919 | 33 | 17.4603 | 156 | 5.9459 | 3.8321 | 8.3032 | 225 |
| base_plus_r3 | 71.1712 | 29 | 15.3439 | 160 | 5.2252 | 3.3451 | 7.2824 | 225 |

### turno 1

| Conjunto | EX % | Errores base recuperados | % de errores base | Errores restantes | ΔEX pp | IC inferior | IC superior | Diálogos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_eight_with_ag | 84.8889 | 12 | 26.0870 | 34 | 5.3333 | 2.6667 | 8.4444 | 225 |
| all_seven | 84.8889 | 12 | 26.0870 | 34 | 5.3333 | 2.6667 | 8.4444 | 225 |
| base_plus_ej1 | 83.1111 | 8 | 17.3913 | 38 | 3.5556 | 1.3333 | 6.2222 | 225 |
| base_plus_ej2 | 83.1111 | 8 | 17.3913 | 38 | 3.5556 | 1.3333 | 6.2222 | 225 |
| base_plus_ej3 | 83.1111 | 8 | 17.3913 | 38 | 3.5556 | 1.3333 | 6.2222 | 225 |
| base_plus_mvp4 | 79.5556 | 0 | 0.0000 | 46 | 0.0000 | 0.0000 | 0.0000 | 225 |
| base_plus_mvp5 | 84.8889 | 12 | 26.0870 | 34 | 5.3333 | 2.6667 | 8.4444 | 225 |
| base_plus_r1 | 79.5556 | 0 | 0.0000 | 46 | 0.0000 | 0.0000 | 0.0000 | 225 |
| base_plus_r2 | 79.5556 | 0 | 0.0000 | 46 | 0.0000 | 0.0000 | 0.0000 | 225 |
| base_plus_r3 | 79.5556 | 0 | 0.0000 | 46 | 0.0000 | 0.0000 | 0.0000 | 225 |

### todos

| Conjunto | EX % | Errores base recuperados | % de errores base | Errores restantes | ΔEX pp | IC inferior | IC superior | Diálogos |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_eight_with_ag | 82.0513 | 95 | 40.4255 | 140 | 12.1795 | 9.4750 | 15.1207 | 225 |
| all_seven | 81.9231 | 94 | 40.0000 | 141 | 12.0513 | 9.3589 | 14.9485 | 225 |
| base_plus_ej1 | 75.6410 | 45 | 19.1489 | 190 | 5.7692 | 3.8412 | 8.0001 | 225 |
| base_plus_ej2 | 75.3846 | 43 | 18.2979 | 192 | 5.5128 | 3.7418 | 7.3699 | 225 |
| base_plus_ej3 | 75.7692 | 46 | 19.5745 | 189 | 5.8974 | 3.8610 | 8.2262 | 225 |
| base_plus_mvp4 | 76.4103 | 51 | 21.7021 | 184 | 6.5385 | 4.6775 | 8.5678 | 225 |
| base_plus_mvp5 | 78.7179 | 69 | 29.3617 | 166 | 8.8462 | 6.4103 | 11.5044 | 225 |
| base_plus_r1 | 73.2051 | 26 | 11.0638 | 209 | 3.3333 | 2.0672 | 4.6658 | 225 |
| base_plus_r2 | 74.1026 | 33 | 14.0426 | 202 | 4.2308 | 2.7167 | 5.9128 | 225 |
| base_plus_r3 | 73.5897 | 29 | 12.3404 | 206 | 3.7179 | 2.3929 | 5.1769 | 225 |

## Cambios de SQL sin gold

Los recuentos pueden solaparse. La clasificación de cambios no consulta gold; la separación entre ganancias y pérdidas sí depende del EX almacenado.

### t ≥ 2

Ganancias:

| Cambio | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- |
| más condiciones | 2 | 2 | 1 | 3 | 4 | 3 |
| menos condiciones | 7 | 1 | 6 | 1 | 3 | 2 |
| más expresiones SELECT | 8 | 17 | 9 | 10 | 6 | 5 |
| menos expresiones SELECT | 4 | 1 | 3 | 5 | 8 | 10 |
| tablas distintas | 5 | 9 | 7 | 15 | 9 | 18 |
| DISTINCT añadido | 0 | 0 | 0 | 0 | 0 | 0 |
| agregación o GROUP BY añadido | 7 | 10 | 5 | 5 | 4 | 3 |
| solo literales según enmascarar | 0 | 0 | 1 | 0 | 0 | 0 |
| otros | 2 | 4 | 3 | 6 | 8 | 5 |
| Total turnos | 26 | 33 | 29 | 37 | 35 | 38 |
| No analizable o no Query (incluido en otros) | 0 | 0 | 0 | 0 | 0 | 0 |

Pérdidas:

| Cambio | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- |
| más condiciones | 2 | 4 | 2 | 3 | 6 | 2 |
| menos condiciones | 4 | 10 | 9 | 5 | 9 | 9 |
| más expresiones SELECT | 15 | 59 | 13 | 11 | 12 | 5 |
| menos expresiones SELECT | 10 | 7 | 11 | 12 | 17 | 15 |
| tablas distintas | 8 | 20 | 9 | 19 | 18 | 18 |
| DISTINCT añadido | 0 | 0 | 0 | 1 | 0 | 0 |
| agregación o GROUP BY añadido | 11 | 22 | 9 | 6 | 7 | 3 |
| solo literales según enmascarar | 0 | 1 | 1 | 1 | 0 | 1 |
| otros | 8 | 30 | 6 | 10 | 13 | 9 |
| Total turnos | 48 | 118 | 50 | 50 | 66 | 46 |
| No analizable o no Query (incluido en otros) | 0 | 18 | 0 | 0 | 0 | 0 |

### turno 1

Ganancias:

| Cambio | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- |
| más condiciones | 0 | 0 | 0 | 0 | 0 | 0 |
| menos condiciones | 0 | 0 | 0 | 0 | 0 | 0 |
| más expresiones SELECT | 0 | 0 | 0 | 0 | 0 | 0 |
| menos expresiones SELECT | 0 | 0 | 0 | 1 | 1 | 1 |
| tablas distintas | 0 | 0 | 0 | 5 | 4 | 5 |
| DISTINCT añadido | 0 | 0 | 0 | 0 | 0 | 0 |
| agregación o GROUP BY añadido | 0 | 0 | 0 | 1 | 1 | 1 |
| solo literales según enmascarar | 0 | 0 | 0 | 0 | 0 | 0 |
| otros | 0 | 0 | 0 | 1 | 2 | 1 |
| Total turnos | 0 | 0 | 0 | 8 | 8 | 8 |
| No analizable o no Query (incluido en otros) | 0 | 0 | 0 | 0 | 0 | 0 |

Pérdidas:

| Cambio | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- |
| más condiciones | 0 | 0 | 0 | 0 | 0 | 0 |
| menos condiciones | 0 | 0 | 0 | 0 | 1 | 0 |
| más expresiones SELECT | 0 | 0 | 0 | 0 | 1 | 0 |
| menos expresiones SELECT | 0 | 0 | 0 | 3 | 3 | 3 |
| tablas distintas | 0 | 0 | 0 | 8 | 10 | 8 |
| DISTINCT añadido | 0 | 0 | 0 | 0 | 0 | 0 |
| agregación o GROUP BY añadido | 0 | 0 | 0 | 2 | 2 | 2 |
| solo literales según enmascarar | 0 | 0 | 0 | 0 | 0 | 0 |
| otros | 0 | 0 | 0 | 3 | 2 | 3 |
| Total turnos | 0 | 0 | 0 | 14 | 15 | 14 |
| No analizable o no Query (incluido en otros) | 0 | 0 | 0 | 0 | 0 | 0 |

### todos

Ganancias:

| Cambio | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- |
| más condiciones | 2 | 2 | 1 | 3 | 4 | 3 |
| menos condiciones | 7 | 1 | 6 | 1 | 3 | 2 |
| más expresiones SELECT | 8 | 17 | 9 | 10 | 6 | 5 |
| menos expresiones SELECT | 4 | 1 | 3 | 6 | 9 | 11 |
| tablas distintas | 5 | 9 | 7 | 20 | 13 | 23 |
| DISTINCT añadido | 0 | 0 | 0 | 0 | 0 | 0 |
| agregación o GROUP BY añadido | 7 | 10 | 5 | 6 | 5 | 4 |
| solo literales según enmascarar | 0 | 0 | 1 | 0 | 0 | 0 |
| otros | 2 | 4 | 3 | 7 | 10 | 6 |
| Total turnos | 26 | 33 | 29 | 45 | 43 | 46 |
| No analizable o no Query (incluido en otros) | 0 | 0 | 0 | 0 | 0 | 0 |

Pérdidas:

| Cambio | r1 | r2 | r3 | ej1 | ej2 | ej3 |
| --- | --- | --- | --- | --- | --- | --- |
| más condiciones | 2 | 4 | 2 | 3 | 6 | 2 |
| menos condiciones | 4 | 10 | 9 | 5 | 10 | 9 |
| más expresiones SELECT | 15 | 59 | 13 | 11 | 13 | 5 |
| menos expresiones SELECT | 10 | 7 | 11 | 15 | 20 | 18 |
| tablas distintas | 8 | 20 | 9 | 27 | 28 | 26 |
| DISTINCT añadido | 0 | 0 | 0 | 1 | 0 | 0 |
| agregación o GROUP BY añadido | 11 | 22 | 9 | 8 | 9 | 5 |
| solo literales según enmascarar | 0 | 1 | 1 | 1 | 0 | 1 |
| otros | 8 | 30 | 6 | 13 | 15 | 12 |
| Total turnos | 48 | 118 | 50 | 64 | 81 | 60 |
| No analizable o no Query (incluido en otros) | 0 | 18 | 0 | 0 | 0 | 0 |

## Suelo de ruido

null: no se proporcionaron repeticiones de base.

## Validación y límites

- all_completed_train: true.
- category_partition: true.
- oracle_matches_stability: true.
- same_780_keys: true.
- same_questions_gold_db: true.
- Contradicciones con el handoff: 0.
- Sin repeticiones de base no se separa la variación entre ejecuciones del efecto de los módulos.
- Las ejecuciones conservan historiales predichos propios. Los cruces y techos mezclan resultados sin regenerar el historial de una política combinada.
- EX y las categorías son las medidas almacenadas o las heurísticas importadas; las diferencias de SQL describen cambios y no establecen causalidad.
- Los intervalos describen remuestreo de diálogos de esta muestra de ajuste; no constituyen validación de selección de variantes o de reglas.
