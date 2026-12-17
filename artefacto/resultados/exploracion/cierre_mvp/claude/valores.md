# Búsqueda de valores aplicada fuera de línea (análisis C, versión de Claude Code)

Análisis *post hoc* y exploratorio, sin llamadas al modelo: `ValueFixer` se aplica al SQL ya generado, se vuelve a ejecutar y se puntúa con la métrica oficial. `ag` y `base` son la muestra de ajuste (SParC *train*); `g_ag` y `g_e2`, las ejecuciones de R21 (CoSQL *train*, solo agregados). IC del 95 % por *bootstrap* pareado por diálogo.

## Comprobación previa

| Ejecución | Turnos | El SQL guardado reproduce el EX guardado |
|---|---:|---:|
| ag | 780 | 780 (100.0 %) |
| base | 780 | 780 (100.0 %) |
| g_ag | 3087 | 3087 (100.0 %) |
| g_e2 | 3087 | 3087 (100.0 %) |

## Simulación sobre el SQL final (criterios C1 y C2)

| Ejecución | Literales: exactos / sustituidos / sin coincidencia / ambiguos / sin tabla | Turnos con sustitución | Victorias | Pérdidas | ΔEX t ≥ 2 (IC) | ΔEX todos (IC) | Errores de valor t ≥ 2: antes → después | Vacíos: antes → después |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ag | 276 / 1 / 25 / 0 / 0 | 1 | 0 | 0 | +0.00 (+0.00; +0.00) | +0.00 (+0.00; +0.00) | 2 → 2 | 47 → 46 |
| base | 284 / 1 / 19 / 0 / 1 | 1 | 0 | 0 | +0.00 (+0.00; +0.00) | +0.00 (+0.00; +0.00) | 3 → 3 | 42 → 41 |
| g_ag | 917 / 94 / 214 / 0 / 2 | 88 | 62 | 1 | +2.06 (+1.35; +2.81) | +1.98 (+1.35; +2.65) | 53 → 36 | 294 → 231 |
| g_e2 | 936 / 87 / 194 / 0 / 3 | 83 | 59 | 0 | +1.97 (+1.29; +2.69) | +1.91 (+1.30; +2.55) | 50 → 30 | 262 → 209 |

**Turnos con sustitución, por tipo y posición (victorias / pérdidas / sin cambio).**

| Ejecución | Solo mayúsculas | Otro (espacios) | t = 1 | t = 2 | t = 3 | t ≥ 4 |
|---|---|---|---|---|---|---|
| ag | 0 / 0 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 1 | 0 / 0 / 0 |
| base | 0 / 0 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 1 | 0 / 0 / 0 |
| g_ag | 57 / 1 / 25 | 5 / 0 / 0 | 16 / 0 / 3 | 21 / 0 / 5 | 16 / 0 / 9 | 9 / 1 / 8 |
| g_e2 | 54 / 0 / 24 | 5 / 0 / 0 | 16 / 0 / 3 | 20 / 0 / 6 | 14 / 0 / 8 | 9 / 0 / 7 |

**Lo que queda fuera del alcance de la búsqueda exacta (turnos erróneos t ≥ 2 tras aplicarla).**

| Ejecución | Turnos erróneos t ≥ 2 | Con literal sin coincidencia | Con literal ambiguo | Con columna sin tabla resuelta |
|---|---:|---:|---:|---:|
| ag | 198 | 14 | 0 | 0 |
| base | 189 | 10 | 0 | 1 |
| g_ag | 744 | 143 | 0 | 0 |
| g_e2 | 721 | 123 | 0 | 1 |

## Simulación en el punto del flujo donde actúa la configuración

La búsqueda se aplica a cada SQL antes de ejecutarlo, siguiendo la traza guardada. Si un SQL corregido deja de dar resultado vacío, el flujo se detiene ahí (se evita la corrección o el escalado). Cuando el SQL cambia pero el flujo habría seguido con llamadas que no se hicieron, el turno se marca como no simulable y se usa el SQL final corregido.

| Ejecución | ΔEX t ≥ 2 (IC) | ΔEX todos (IC) | Victorias | Pérdidas | Correcciones evitadas | Escalados evitados | SQL aceptado corregido | Final corregido | No simulables |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ag | +0.00 (+0.00; +0.00) | +0.00 (+0.00; +0.00) | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| base | +0.18 (+0.00; +0.55) | +0.13 (+0.00; +0.39) | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| g_ag | +2.01 (+1.30; +2.77) | +1.94 (+1.31; +2.62) | 62 | 2 | 63 | 0 | 25 | 1 | 0 |
| g_e2 | +2.06 (+1.34; +2.83) | +1.98 (+1.33; +2.66) | 63 | 2 | 4 | 54 | 30 | 0 | 0 |

## Criterios fijados de antemano

C1 (en las cuatro ejecuciones, ΔEX t ≥ 2 ≥ 0 y pérdidas ≤ victorias): verdadero.
C2 (en `g_e2`, límite inferior del IC de ΔEX t ≥ 2 ≥ 0): verdadero.

## Límites

- Los turnos posteriores conservan el historial de la ejecución original: un SQL corregido no se propaga al estado.
- La simulación del flujo no reproduce las llamadas que el modelo habría hecho tras un SQL distinto (turnos no simulables).
- La búsqueda solo trata comparaciones `=`, `!=` e `IN` entre una columna y un literal de texto, con coincidencia insensible a mayúsculas y espacios.
- EX se calcula con `score_turn`, como en el arnés. Los tiempos del buscador están en `valores_tiempo.json` (no deterministas).
