# Políticas sin oro para recuperar las pérdidas (análisis B, versión de Claude Code)

Análisis *post hoc* y exploratorio. Cada política elige, turno a turno, la salida guardada de una de las siete ejecuciones de Ag+E2 (línea base, `r1`–`r3`, `ej1`–`ej3`) con información disponible en ejecución. La regla de cada familia se elige en cuatro pliegues de diálogos y se aplica al quinto (5 pliegues, semilla 2026); los cinco pliegues de validación se juntan, de modo que cada turno se puntúa con una regla no elegida sobre él. Toda familia incluye «siempre base». IC del 95 % por *bootstrap* pareado por diálogo (10 000 remuestras, semilla 2026).

Candidatos por familia: F0 6, F1 229, F2 115, F3 58, F4 8084, F5 617.

| Familia | Descripción | ΔEX t ≥ 2 en validación (IC) | ΔEX t = 1 | Regla más elegida (veces de 5) | Mejor en muestra: ΔEX t ≥ 2 | B1 |
|---|---|---:|---:|---|---:|---|
| F0 | módulo siempre (referencia) | -2.52 (-6.69; +1.65) | -2.67 | siempre ej3 (4) | -1.44 | — |
| F1 | compuerta antes de generar (1 generación) | -2.34 (-5.21; +0.54) | -1.78 | ej3 si turno >= 3 (1) | +0.72 | falso |
| F2 | selector tras generar (2 generaciones) | -1.62 (-3.39; +0.00) | +0.00 | base; r1 si difieren y variante añade condiciones (1) | +1.26 | falso |
| F3 | voto por resultado de ejecución (3 a 7 generaciones) | +0.18 (-2.22; +2.53) | -2.67 | voto base+ej1+ej3 (3) | +2.16 | falso |
| F4 | reglas de hasta dos condiciones de F1 y F2 (1 o 2 generaciones) | -3.06 (-5.53; -0.68) | +0.00 | ej3 si turno >= 3 y coseno_max >= 0.872 (1) | +1.80 | falso |
| F5 | fuera del encargo: acuerdo con otra variante del mismo módulo, sola o con otra condición (4 generaciones) | +1.26 (-1.27; +3.94) | -1.78 | base; ej3 si turno >= 3 y difieren y un hermano coincide con la variante (2) | +2.88 | falso (fuera del encargo) |

## Robustez: 20 particiones distintas en pliegues

| Familia | ΔEX t ≥ 2 en validación: media | mínimo | máximo | Particiones con ΔEX ≥ 2 pp | Particiones con ΔEX > 0 |
|---|---:|---:|---:|---:|---:|
| F0 | -2.51 | -6.67 | -1.44 | 0 de 20 | 0 de 20 |
| F1 | -2.77 | -3.60 | -1.80 | 0 de 20 | 0 de 20 |
| F2 | -1.18 | -3.24 | +0.00 | 0 de 20 | 0 de 20 |
| F3 | +0.96 | +0.18 | +2.16 | 1 de 20 | 20 de 20 |
| F4 | -1.91 | -3.24 | -0.72 | 0 de 20 | 0 de 20 |
| F5 | +1.13 | -0.72 | +2.16 | 1 de 20 | 19 de 20 |

## Mejor regla en muestra (optimista: elegida y puntuada en los mismos turnos)

| Familia | Regla | Generaciones | ΔEX t ≥ 2 (IC) | Victorias / pérdidas t ≥ 2 | ΔEX t = 1 | Diferencia detectable con 1018 diálogos (pp, aprox.) |
|---|---|---:|---:|---:|---:|---:|
| F0 | siempre ej3 | 1 | -1.44 (-5.49; +2.74) | 38 / 46 | -2.67 | 2.75 |
| F1 | ej3 si anafora | 1 | +0.72 (-2.15; +3.76) | 29 / 25 | +0.00 | 1.96 |
| F2 | base; ej3 si difieren y base escalada, variante no | 2 | +1.26 (+0.36; +2.38) | 7 / 0 | +0.44 | 0.70 |
| F3 | voto base+ej1+ej3 | 3 | +2.16 (-0.55; +5.10) | 26 / 14 | -2.22 | 1.90 |
| F4 | base; ej3 si palabras < 9 y difieren y variante más corta | 2 | +1.80 (-0.37; +4.18) | 22 / 12 | +0.89 | 1.57 |
| F5 | base; ej3 si anafora y difieren y un hermano coincide con la variante | 4 | +2.88 (+0.72; +5.35) | 26 / 10 | +0.00 | 1.56 |

## Reglas elegidas por pliegue (semilla 2026)

| Familia | Pliegue | Regla | Generaciones | Neto en entrenamiento | Neto en validación |
|---|---:|---|---:|---:|---:|
| F0 | 0 | siempre ej3 | 1 | -2 | -6 |
| F0 | 1 | siempre ej3 | 1 | +1 | -9 |
| F0 | 2 | siempre ej1 | 1 | -9 | -4 |
| F0 | 3 | siempre ej3 | 1 | -9 | +1 |
| F0 | 4 | siempre ej3 | 1 | -12 | +4 |
| F1 | 0 | ej3 si turno >= 3 | 1 | +7 | -4 |
| F1 | 1 | ej1 si palabras >= 7 | 1 | +7 | -6 |
| F1 | 2 | ej1 si anafora | 1 | +6 | -3 |
| F1 | 3 | ej3 si anafora | 1 | +4 | +0 |
| F1 | 4 | ej3 si tablas_esquema < 4 | 1 | +2 | +0 |
| F2 | 0 | base; r1 si difieren y variante añade condiciones | 2 | +7 | -3 |
| F2 | 1 | base; ej3 si difieren y tablas distintas | 2 | +8 | -3 |
| F2 | 2 | base; ej1 si difieren y variante añade condiciones | 2 | +7 | -3 |
| F2 | 3 | base; ej1 si difieren y base escalada, variante no | 2 | +6 | +0 |
| F2 | 4 | base; ej2 si base vacía o con error y variante no | 2 | +4 | +0 |
| F3 | 0 | voto base+ej2+ej3 | 3 | +12 | -2 |
| F3 | 1 | voto base+ej1+ej3 | 3 | +16 | -4 |
| F3 | 2 | voto base+ej1+ej3 | 3 | +11 | +1 |
| F3 | 3 | voto base+ej1+ej3 | 3 | +9 | +3 |
| F3 | 4 | voto base+ej2+ej3 | 3 | +7 | +3 |
| F4 | 0 | ej3 si turno >= 3 y coseno_max >= 0.872 | 1 | +10 | -4 |
| F4 | 1 | ej3 si turno >= 3 y margen_coseno >= 0.00558 | 1 | +12 | -5 |
| F4 | 2 | base; ej1 si anafora y difieren y variante más corta | 2 | +12 | -5 |
| F4 | 3 | base; ej3 si difieren y variante quita columnas y difieren y tablas distintas | 2 | +9 | -2 |
| F4 | 4 | ej1 si palabras >= 9 y anafora | 1 | +7 | -1 |
| F5 | 0 | base; ej3 si turno >= 3 y difieren y un hermano coincide con la variante | 4 | +16 | -1 |
| F5 | 1 | base; ej3 si difieren y un hermano coincide con la variante | 4 | +17 | -3 |
| F5 | 2 | base; ej3 si coseno_max >= 0.854 y difieren y un hermano coincide con la variante | 4 | +14 | +1 |
| F5 | 3 | base; ej3 si anafora y difieren y un hermano coincide con la variante | 4 | +13 | +3 |
| F5 | 4 | base; ej3 si turno >= 3 y difieren y un hermano coincide con la variante | 4 | +8 | +7 |

## Comprobación de determinismo

Turnos de MVP-4 con el módulo inactivo y el mismo historial que la línea base (llamada nueva al modelo, temperatura 0):

| Variante | Turnos | Mismo SQL |
|---|---:|---:|
| r1 | 218 | 218 |
| r2 | 205 | 205 |
| r3 | 217 | 217 |

En el turno 1, `ej1` y `ej3` reciben la misma entrada: su SQL coincide en 225 de 225 turnos. Su acuerdo en el turno 1 no es, por tanto, una señal independiente (afecta a F2, F3 y F4).

## Criterios fijados de antemano

B1 (ΔEX t ≥ 2 en validación ≥ 2 pp y límite inferior del IC > 0): F1 falso, F2 falso, F3 falso, F4 falso.
B2 (B1 con una sola generación por turno, F1): falso.

## Límites

- Mezclar turnos de ejecuciones distintas ignora que cada una tiene su propio historial predicho.
- La comparación de resultados usa las filas guardadas, que se cortan en 100: base 35, r1 35, r2 39, r3 35, ej1 36, ej2 38, ej3 35 turnos llegan al tope.
- Los umbrales salen de los cuantiles de cada rasgo en los turnos t ≥ 2 de toda la muestra (sin oro).
- «Esquema restringido» y «SQL previo analizable» no se usan como rasgos: valen lo mismo en 554 y 553 de los 555 turnos t ≥ 2.
- El IC no incluye la variación debida a la elección de la regla; la tabla de robustez la muestra.
- La diferencia detectable es orientativa: 2,80 × error estándar del *bootstrap*, escalado de 225 a 1018 diálogos, y supone la misma variabilidad por diálogo en CoSQL.
- La compuerta de 1018 diálogos detecta unos 2,75 pp (`resultados/ejemplos/ajuste/potencia.json`).
