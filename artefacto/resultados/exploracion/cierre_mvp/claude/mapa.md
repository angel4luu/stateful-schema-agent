# Mapa conjunto de errores de MVP-4 y MVP-5 (análisis A, versión de Claude Code)

Análisis *post hoc* y exploratorio sobre la muestra de ajuste (225 diálogos, 780 turnos; 555 con t ≥ 2). Línea base: Ag+E2. Sin llamadas al modelo. Los IC son del 95 %, por *bootstrap* pareado por diálogo (10 000 remuestras, semilla 2026).

## 1. ΔEX, victorias y pérdidas frente a Ag+E2

| Ejecución | ΔEX t ≥ 2 (IC) | Vict. t ≥ 2 | Pérd. t ≥ 2 | ΔEX t = 1 (IC) | Neto t=1 | t=2 | t=3 | t≥4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r1 | -3.96 (-7.55; -0.55) | 26 | 48 | +0.00 (+0.00; +0.00) | +0.0 | -5.8 | -4.4 | +0.9 |
| r2 | -15.32 (-20.40; -10.31) | 33 | 118 | +0.00 (+0.00; +0.00) | +0.0 | -12.0 | -18.2 | -16.2 |
| r3 | -3.78 (-7.69; -0.18) | 29 | 50 | +0.00 (+0.00; +0.00) | +0.0 | -4.4 | -4.0 | -1.9 |
| ej1 | -2.34 (-6.43; +1.78) | 37 | 50 | -2.67 (-6.67; +1.33) | -2.7 | -6.2 | +0.0 | +0.9 |
| ej2 | -5.59 (-9.80; -1.43) | 35 | 66 | -3.11 (-7.56; +0.89) | -3.1 | -9.3 | -4.0 | -0.9 |
| ej3 | -1.44 (-5.49; +2.74) | 38 | 46 | -2.67 (-6.67; +1.33) | -2.7 | -4.9 | +0.0 | +2.9 |

Referencia, Ag+E2 frente a Ag: ΔEX t ≥ 2 +1.62 (-1.40; +4.79), 32 victorias y 23 pérdidas.

No hay repeticiones de la línea base: el suelo de ruido entre ejecuciones no se conoce.

**Victorias: categoría del error de la línea base que desaparece (t ≥ 2).**

| Ejecución | error | distraccion | herencia | tabla_faltante | tabla_extra | seleccion | condicion | agrupacion_orden | otros |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| r1 | 0 | 1 | 2 | 1 | 1 | 13 | 5 | 1 | 2 |
| r2 | 1 | 4 | 4 | 2 | 1 | 16 | 3 | 1 | 1 |
| r3 | 1 | 1 | 3 | 2 | 1 | 14 | 5 | 0 | 2 |
| ej1 | 0 | 11 | 4 | 0 | 2 | 11 | 4 | 1 | 4 |
| ej2 | 2 | 3 | 4 | 1 | 2 | 12 | 4 | 2 | 5 |
| ej3 | 0 | 13 | 4 | 0 | 2 | 9 | 5 | 1 | 4 |

**Pérdidas: categoría del error nuevo (t ≥ 2).**

| Ejecución | error | distraccion | herencia | tabla_faltante | tabla_extra | seleccion | condicion | agrupacion_orden | otros |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| r1 | 0 | 2 | 3 | 4 | 2 | 26 | 3 | 4 | 4 |
| r2 | 19 | 5 | 9 | 6 | 1 | 67 | 3 | 4 | 4 |
| r3 | 0 | 1 | 4 | 8 | 1 | 25 | 5 | 4 | 2 |
| ej1 | 0 | 6 | 6 | 7 | 2 | 16 | 2 | 7 | 4 |
| ej2 | 0 | 10 | 4 | 6 | 3 | 26 | 4 | 8 | 5 |
| ej3 | 0 | 5 | 6 | 9 | 3 | 11 | 4 | 6 | 2 |

## 2. Tasa de acierto sobre el error objetivo (t ≥ 2)

**Objetivo: errores de herencia.**

| Variante | Base con error | Reparados | Base correctos | Rotos | Rotos con error objetivo | Errores objetivo nuevos | Con error (variante) |
|---|---:|---:|---:|---:|---:|---:|---:|
| r1 | 63 | 3 (4.8 %) | 366 | 48 (13.1 %) | 7 | 9 | 61 |
| r2 | 63 | 9 (14.3 %) | 366 | 118 (32.2 %) | 21 | 27 | 68 |
| r3 | 63 | 4 (6.3 %) | 366 | 50 (13.7 %) | 11 | 13 | 64 |
| ej1 | 63 | 17 (27.0 %) | 366 | 50 (13.7 %) | 17 | 22 | 56 |
| ej2 | 63 | 8 (12.7 %) | 366 | 66 (18.0 %) | 22 | 33 | 73 |
| ej3 | 63 | 20 (31.7 %) | 366 | 46 (12.6 %) | 15 | 20 | 50 |

**Objetivo: errores de seleccion.**

| Variante | Base con error | Reparados | Base correctos | Rotos | Rotos con error objetivo | Errores objetivo nuevos | Con error (variante) |
|---|---:|---:|---:|---:|---:|---:|---:|
| r1 | 77 | 13 (16.9 %) | 366 | 48 (13.1 %) | 26 | 36 | 94 |
| r2 | 77 | 16 (20.8 %) | 366 | 118 (32.2 %) | 67 | 80 | 134 |
| r3 | 77 | 14 (18.2 %) | 366 | 50 (13.7 %) | 25 | 36 | 88 |
| ej1 | 77 | 11 (14.3 %) | 366 | 50 (13.7 %) | 16 | 27 | 82 |
| ej2 | 77 | 12 (15.6 %) | 366 | 66 (18.0 %) | 26 | 39 | 87 |
| ej3 | 77 | 9 (11.7 %) | 366 | 46 (12.6 %) | 11 | 25 | 82 |

## 3. Efecto sistemático o disperso (t ≥ 2)

| MVP | Pérdidas en 1 / 2 / 3 variantes | Victorias en 1 / 2 / 3 variantes | Pérdidas compartidas por variante (%) |
|---|---|---|---|
| mvp4 | 93 / 21 / 27 | 23 / 19 / 9 | r1: 91.7, r2: 31.4, r3: 84.0 |
| mvp5 | 46 / 25 / 22 | 19 / 23 / 15 | ej1: 86.0, ej2: 62.1, ej3: 69.6 |

Entre MVP: 26 turnos reparados por alguna variante de cada MVP (25 solo por MVP-4, 31 solo por MVP-5); 60 rotos por alguna de cada uno (81 solo por MVP-4, 33 solo por MVP-5).

## 4. Estabilidad en las siete ejecuciones de Ag+E2

| Turnos | n | Correctos en las 7 | Erróneos en las 7 | Mixtos | Errores de la base | Reparados por alguna variante |
|---|---:|---:|---:|---:|---:|---:|
| t2 | 555 | 192 | 107 | 256 | 189 | 82 |
| t1 | 225 | 160 | 34 | 31 | 46 | 12 |

Aciertos de 7 (t ≥ 2): 0: 107, 1: 35, 2: 30, 3: 36, 4: 24, 5: 47, 6: 84, 7: 192.
Erróneos en las 7 por categoría (t ≥ 2): error: 2, distraccion: 10, herencia: 19, tabla_faltante: 7, tabla_extra: 2, seleccion: 46, condicion: 4, agrupacion_orden: 10, otros: 7.

## 5. Techos con el SQL de referencia (oráculo; no alcanzables en ejecución)

| Combinación | EX t ≥ 2 | ΔEX frente a la base (IC) |
|---|---:|---:|
| base+r1 | 70.63 % | +4.68 (+2.91; +6.56) |
| base+r2 | 71.89 % | +5.95 (+3.83; +8.30) |
| base+r3 | 71.17 % | +5.23 (+3.35; +7.28) |
| base+ej1 | 72.61 % | +6.67 (+4.41; +9.29) |
| base+ej2 | 72.25 % | +6.31 (+4.22; +8.55) |
| base+ej3 | 72.79 % | +6.85 (+4.45; +9.62) |
| base+mvp4 | 75.14 % | +9.19 (+6.58; +12.03) |
| base+mvp5 | 76.22 % | +10.27 (+7.48; +13.39) |
| las_7 | 80.72 % | +14.77 (+11.45; +18.31) |

## 6. Mecanismo de las pérdidas y victorias, sin oro (t ≥ 2; etiquetas no excluyentes)

**Perdidas.**

| Variante | n | mismo_sql | no_comparable | solo_literal | tablas_distintas | condicion_anadida | condicion_quitada | columna_anadida | columna_quitada | distinct_anadido | distinct_quitado | agregacion_anadida | agregacion_quitada | orden_agrupacion_distinto | otro |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| r1 | 48 | 0 | 3 | 0 | 8 | 3 | 5 | 27 | 17 | 0 | 0 | 6 | 6 | 16 | 0 |
| r2 | 118 | 0 | 23 | 1 | 18 | 13 | 14 | 75 | 23 | 0 | 0 | 1 | 1 | 35 | 2 |
| r3 | 50 | 0 | 1 | 1 | 9 | 3 | 10 | 25 | 19 | 0 | 0 | 6 | 10 | 20 | 0 |
| ej1 | 50 | 0 | 7 | 1 | 17 | 7 | 8 | 18 | 21 | 1 | 0 | 4 | 4 | 19 | 0 |
| ej2 | 66 | 0 | 7 | 0 | 17 | 12 | 12 | 23 | 29 | 0 | 0 | 6 | 11 | 24 | 1 |
| ej3 | 46 | 0 | 9 | 1 | 13 | 6 | 8 | 14 | 18 | 0 | 0 | 3 | 8 | 14 | 1 |

**Victorias.**

| Variante | n | mismo_sql | no_comparable | solo_literal | tablas_distintas | condicion_anadida | condicion_quitada | columna_anadida | columna_quitada | distinct_anadido | distinct_quitado | agregacion_anadida | agregacion_quitada | orden_agrupacion_distinto | otro |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| r1 | 26 | 0 | 2 | 0 | 5 | 7 | 8 | 13 | 8 | 0 | 0 | 2 | 1 | 8 | 0 |
| r2 | 33 | 0 | 0 | 0 | 9 | 4 | 3 | 25 | 11 | 0 | 0 | 4 | 0 | 10 | 2 |
| r3 | 29 | 0 | 1 | 1 | 7 | 6 | 8 | 15 | 10 | 0 | 0 | 3 | 0 | 8 | 0 |
| ej1 | 37 | 0 | 7 | 0 | 15 | 11 | 11 | 17 | 18 | 0 | 0 | 1 | 0 | 8 | 2 |
| ej2 | 35 | 0 | 4 | 0 | 9 | 7 | 7 | 11 | 16 | 0 | 0 | 2 | 0 | 9 | 2 |
| ej3 | 38 | 0 | 7 | 0 | 18 | 7 | 7 | 16 | 23 | 0 | 0 | 2 | 0 | 10 | 1 |

## 7. Efectos en el flujo (todos los turnos)

| Ejecución | EX t ≥ 2 | EX t = 1 | Escalados | Corregidos | Errores de ejecución | Resultado vacío | Tokens de entrada/turno |
|---|---:|---:|---:|---:|---:|---:|---:|
| ag | 64.32 % | 79.56 % | 0.0 % | 2.82 % | 1.41 % | 6.03 % | 8734.7 |
| base | 65.95 % | 79.56 % | 9.36 % | 1.67 % | 0.64 % | 5.38 % | 4120.9 |
| r1 | 61.98 % | 79.56 % | 10.13 % | 2.69 % | 0.64 % | 5.26 % | 4434.3 |
| r2 | 50.63 % | 79.56 % | 20.9 % | 4.62 % | 4.23 % | 4.49 % | 5601.8 |
| r3 | 62.16 % | 79.56 % | 10.26 % | 2.56 % | 0.51 % | 5.0 % | 4392.1 |
| ej1 | 63.6 % | 76.89 % | 10.38 % | 2.44 % | 1.15 % | 5.38 % | 4560.7 |
| ej2 | 60.36 % | 76.44 % | 10.9 % | 2.18 % | 1.28 % | 5.77 % | 4937.4 |
| ej3 | 64.5 % | 76.89 % | 9.87 % | 2.56 % | 0.9 % | 5.38 % | 4465.3 |

## 8. Misma entrada, misma salida

Turnos de MVP-4 en los que el módulo no actuó, con el mismo historial que la línea base y llamada nueva al modelo.

| Variante | Turnos con la misma entrada | Mismo SQL | Mismo EX |
|---|---:|---:|---:|
| r1 | 218 | 218 | 218 |
| r2 | 205 | 205 | 205 |
| r3 | 217 | 217 | 217 |

## Criterios fijados de antemano

| MVP | Objetivo | Mejor variante | Neto en el objetivo | Reparados | Rotos fuera del objetivo | A1 |
|---|---|---|---:|---:|---:|---|
| mvp4 | herencia | r3 | -7 | 4 | 39 | falso |
| mvp5 | seleccion | ej3 | -2 | 9 | 35 | falso |

A2 (porcentaje de las pérdidas de cada variante compartidas con otra del mismo MVP): sección 3.

## Límites

- Cada ejecución tiene su propio historial predicho: un turno roto puede deberse a un turno anterior distinto.
- Solo hay una ejecución de la línea base. La decodificación usa temperatura 0 y, en los turnos de MVP-4 con la misma entrada que la línea base (sección 8), el SQL se repite: las diferencias entre ejecuciones se atribuyen al cambio de la entrada, no al muestreo.
- Las categorías provienen de reglas sobre el SQL (`clasificar`), no de una revisión manual.
