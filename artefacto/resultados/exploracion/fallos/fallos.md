<!-- Generado por fallos.py; no editar. -->
# Fallos de Ag+E2 en el gate R21 (CoSQL train, ≈ 100 tablas)

Análisis posterior, sin veredicto. Errores (EX = 0) en t ≥ 2: Ag+E2 764, Ag 789. Categoría principal por prioridad; «múltiple» cuenta cada componente que difiere.

| Categoría | Ag+E2 principal (%) | Ag+E2 múltiple (%) | Ag principal (%) | Candidato (hipótesis de diseño) |
|---|---:|---:|---:|---|
| herencia | 28.01 | 31.02 | 27.0 | análisis del discurso y la correferencia: decidir si el turno continúa o cambia de tema (PI1) |
| seleccion | 25.26 | 26.96 | 27.0 | ejemplos en la entrada; edición del SQL previo (PI2) |
| condicion | 12.96 | 29.06 | 13.81 | herramientas de búsqueda de valores; enriquecimiento con el contenido (PI3) |
| otros | 9.69 | 9.69 | 8.49 | revisión manual (formato de valores, referencias discutibles) |
| tabla_faltante | 8.77 | 16.75 | 8.24 | vinculación explícita; inferencia de joins por el grafo de claves foráneas (PI3) |
| tabla_extra | 5.24 | 26.57 | 6.59 | vinculación explícita; edición del SQL previo (PI2, PI3) |
| distraccion | 5.1 | 5.1 | 3.42 | vinculación explícita por el modelo; recuperación por embeddings (PI3) |
| agrupacion_orden | 3.93 | 17.54 | 3.93 | ejemplos en la entrada; razonamiento guiado (PI3) |
| error | 1.05 | 1.05 | 1.52 | corrección del primer intento (hoy solo en el respaldo) |

Errores de selección en Ag+E2 por forma de la respuesta: omite_columnas 61, conteo_o_distinct 46, otras_columnas 35, anade_columnas 26, asterisco 25.
Tablas faltantes en Ag+E2 sin respaldo: {'dentro_subesquema': 53, 'fuera_subesquema': 5}.
Turnos que Ag acierta y Ag+E2 falla, por categoría: herencia 27, distraccion 13, seleccion 13, otros 10, tabla_extra 7, tabla_faltante 6, condicion 4, agrupacion_orden 2, error 1.

Límites: la regla de herencia (R22) no ve las condiciones heredadas dentro de subconsultas, así que la herencia es una cota inferior; los errores de valor (mayúsculas, erratas) caen en «condicion» u «otros».
