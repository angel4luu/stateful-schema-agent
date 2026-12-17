# Registro previo de la confirmación (S2, 003-mvp-estado)

**Estado:** aprobado por la autora el 2026-12-01 (T048), antes de cualquier ejecución de confirmación.
Desde el commit propio de este archivo (T048) no cambian `config/estado.toml`, `src/schema_agent/configs/prompts/`,
`configs/a0.py`, `configs/stateful.py`, `gate/` ni la muestra de confirmación; las ejecuciones de confirmación se
lanzan con `arnes run --prereg specs/003-mvp-estado/preregistro.md`, y `arnes gate` rechaza las que no lleven esta
misma referencia.

## 1. Pregunta y comparación principal

Se contrasta si el estado explícito del esquema con subesquema restringido (C-min) mejora la exactitud de ejecución
(*execution accuracy*, EX) de la línea base sin estado (A0) en los turnos t ≥ 2 de SParC (*train*, grupo de
confirmación), sin perjuicio en la interacción completa ni sobrecoste. B1-min y B2-min se ejecutan para los análisis
secundarios.

## 2. Criterios de la compuerta (spec.md, SC-006 a SC-009)

| Criterio                 | Medida                                                                          | Umbral                                         |
|--------------------------|---------------------------------------------------------------------------------|------------------------------------------------|
| G1(a) mecanismo          | Elementos necesarios en t ≥ 2 de los θ turnos anteriores presentes en el estado | 100 % (historial de referencia, sin modelo)    |
| G1(b) subesquema         | Turnos t ≥ 2 con todas las tablas necesarias en el subesquema de C-min          | ≥ 95 %                                         |
| G2 efecto principal      | EX(C-min) − EX(A0) en t ≥ 2                                                     | ≥ +3 pp e intervalo al 95 % que excluye el 0   |
| G3 sin perjuicio         | IM(C-min) − IM(A0); EX por grupo de turno (2, 3, ≥ 4)                           | IM ≥ −1 pp; cada grupo ≥ −3 pp                 |
| G4 coste                 | Coste medio por turno                                                           | C-min ≤ B2-min y C-min ≤ 1,10 × A0             |
| Procedencia (SC-003)     | Estado registrado = estado reconstruido desde el SQL predicho                   | 100 % de los turnos                            |

La compuerta se supera solo si se cumplen todos los criterios; el informe nombra los que fallan. IM es la
coincidencia de la interacción completa (*interaction match*). Análisis secundarios, sin veredicto (SC-010):
B2-min − A0, C-min − B2-min y B2-min − B1-min con QM, IM y EX. Robustez con el segundo modelo, sin veredicto (SC-011).

## 3. Estadística

- **Unidad:** el diálogo. Proporciones agregadas (aciertos / turnos t ≥ 2) y diferencia en puntos porcentuales.
- **Intervalo:** *bootstrap* pareado por diálogo, 10 000 remuestras, semilla 2026, percentiles al 95 %
  (`gate/stats.py`, `PairedBootstrap`).
- **Tamaño de la muestra** (`resultados/compuerta/potencia.json`): con A0 de la iteración 0
  (`20261201-152745_A0_train_s2026`) y C-min C0 (`20261201-161649_C-min_train_s2026`), SE_aj = 2,636 pp con
  n_aj = 60 diálogos; menor n con 2,80 · SE_aj · √(n_aj / n) ≤ 3 pp y n ≥ 200: **n = 364** de una capacidad de 1193;
  diferencia mínima detectable 3,00 pp (potencia del 80 %, α = 0,05 bilateral).

## 4. Muestra de confirmación

| Campo            | Valor                                                                            |
|------------------|----------------------------------------------------------------------------------|
| Archivo          | `resultados/muestras/s2_confirmation_s2026_n364.json`                            |
| SHA-256          | `9a1ede5b950bfcf593d86d35f6526b4e4d82580548f8d2e4e80a8632f9e3b718`               |
| Grupos           | `resultados/muestras/s2_grupos_s2026.json` (`2d27fa65311a63a2e80f6c250077ff1ce875017b5a1d12dbbfa4a58736f23883`) |
| Contenido        | 364 diálogos, 60 bases, 1493 turnos (1122 con t ≥ 2); ninguna base del ajuste     |
| G1(a) previo     | 100 % (3714/3714), `resultados/compuerta/g1_confirmacion.json`                    |

SParC *dev* no se usa.

## 5. Configuraciones congeladas

| Elemento                                   | Valor                                                              |
|--------------------------------------------|--------------------------------------------------------------------|
| `config/estado.toml`                       | `af272a65946a2a48613c45022cb70aae8d9013e9a0cf08355e7a22fb7b4b1161`  |
| `configs/prompts/a0.txt`                   | `c56fe4d1a27b7f970ef6f6258541459b50a5a53d20b5f9017d2aee7a541f0fe4`  |
| `configs/prompts/estado.txt`               | `5220b66e04e8bdf428872777a9ec92c7a15a5ba06be1c9dd65c9852445e29ab7`  |
| Versiones                                  | A0 «1»; B1-min, B2-min y C-min «1»                                 |
| Parámetros                                 | θ = 2, `lists_v0`, d = 1, K = 3, respaldo `full_schema`            |
| Entorno                                    | Python 3.12.15, sqlglot 30.36.0                                    |
| Código                                     | el commit de este registro previo (T048)                           |

## 6. Modelos y ejecución

- **Modelo principal:** `gemini-2.5-flash-lite` (el del ajuste). Una sola ejecución por configuración; reanudar tras
  una parada por límite de gasto no cuenta como otra.
- **Segundo modelo (robustez, sin veredicto):** `gemini-3.1-flash-lite` (estable; 0,25 / 1,50 USD por millón de
  *tokens*; razonamiento por defecto «minimal»), las mismas cuatro configuraciones sobre la misma muestra (research.md,
  R12).
- **Gasto:** cada ejecución se estima antes con `arnes estimate`. Estimación con el modelo principal: A0 0,103281;
  B1-min 0,114911; B2-min 0,120715; C-min 0,106270 USD. Límites fijados por la autora: 1,00 USD para las cuatro
  ejecuciones del modelo principal y 2,00 USD para las del segundo modelo.

## 7. Si la compuerta falla

Un único rediseño, anotado en research.md antes de ejecutarse, con un nuevo registro previo sobre el grupo de rescate
(mismo n); si vuelve a fallar, el resultado del estado se reporta como exploratorio o negativo, sin tercer intento
(FR-015).
