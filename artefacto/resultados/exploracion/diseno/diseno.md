<!-- Generado por diseno.py; no editar. -->
# Análisis de diseño previo al agente completo

Cotas sobre los 2187 turnos t ≥ 2 de Ag+E2 (R21); asignación con el criterio de refinamiento (consenso → S5; cota ≥ 2.0 pp → iteración; si no, fuera).

| Componente | Lectura (revisión) | Mediana (pp) | Estudios | En Ag+E2 | Cota (pp) | Destino propuesto |
|---|---|---:|---:|---|---:|---|
| Análisis del discurso: reinicio por cambio de tema | oportunidad | 7.25 | 4 | ausente | 1.01 | fuera (cota menor que el margen) |
| Análisis del discurso: qué restricciones heredadas siguen | oportunidad | 7.25 | 4 | ausente | 9.79 | iteración del producto mínimo |
| Herramienta de búsqueda de valores | efecto modesto | 2.53 | 11 | ausente | 2.29 | iteración del producto mínimo |
| Vinculación explícita por el modelo | consenso | 2.62 | 20 | parcial | 6.68 | S5 (comprobación de no perjuicio) |
| Edición explícita del SQL previo | oportunidad | 6.67 | 8 | parcial | 5.08 | iteración del producto mínimo |
| Historial acotado | consenso | 4.16 | 12 | ausente | 2.7 | S5 (comprobación de no perjuicio) |
| Corrección del primer intento | efecto modesto | 1.23 | 12 | parcial | 0.37 | fuera (cota menor que el margen) |
| Razonamiento guiado | efecto modesto | 1.65 | 4 | ausente | 1.37 | fuera (cota menor que el margen) |
| Ejemplos en la entrada | — | — | — | ausente | 8.82 | iteración del producto mínimo |

## Comportamiento

- R21_cosql_n100 · Ag: tokens/turno 8884.1; EX por grupo 1 73.89 (n 900), 2 65.56 (n 900), 3 63.35 (n 783), 4 59.7 (n 335), >4 66.27 (n 169); EX t≥2 por tema continuacion 63.72 (n 2059), cambio_de_tema 67.19 (n 128); por referencia sin_referencia 68.32, con_referencia 55.93
- R21_cosql_n100 · Ag+E2: tokens/turno 4529.1; EX por grupo 1 73.89 (n 900), 2 66.56 (n 900), 3 65.52 (n 783), 4 60.9 (n 335), >4 63.31 (n 169); EX t≥2 por tema continuacion 65.13 (n 2059), cambio_de_tema 64.06 (n 128); por referencia sin_referencia 68.96, con_referencia 57.99; respaldo {'turnos': 359, 'pct_turnos': 11.63, 'ex_pct': 27.3, 'disparo': {'empty': 307, 'error': 52}}; recuerdo del subesquema t≥2 {'turnos': 2178, 'pct': 99.04}
- S3_sparc_original · Ag: tokens/turno 571.5; EX por grupo 1 87.56 (n 225), 2 70.22 (n 225), 3 66.67 (n 225), 4 56.31 (n 103), >4 50.0 (n 2); EX t≥2 por tema continuacion 65.94 (n 552), cambio_de_tema 100.0 (n 3); por referencia con_referencia 64.17, sin_referencia 68.8
- S3_sparc_original · Ag+E1: tokens/turno 584.7; EX por grupo 1 87.56 (n 225), 2 70.22 (n 225), 3 69.33 (n 225), 4 58.25 (n 103), >4 50.0 (n 2); EX t≥2 por tema continuacion 67.39 (n 552), cambio_de_tema 100.0 (n 3); por referencia con_referencia 65.73, sin_referencia 70.09; recuerdo del subesquema t≥2 {'turnos': 555, 'pct': 98.74}
