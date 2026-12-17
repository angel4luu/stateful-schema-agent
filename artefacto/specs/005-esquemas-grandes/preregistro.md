# Registro previo de la confirmación (S4, 005-esquemas-grandes)

**Estado:** aprobado por la autora el 2026-12-02 (T036), antes de cualquier ejecución de confirmación; va en un commit
propio. Desde ese commit no cambian `config/estado.toml`,
`src/schema_agent/configs/`, `src/schema_agent/agentic/`, `src/schema_agent/scale/`, la raíz `n100` ni la muestra de
confirmación; las ejecuciones se lanzan con `arnes run --prereg specs/005-esquemas-grandes/preregistro.md`, y
`arnes efficiency-gate` rechaza las que no lleven esta misma referencia.

## 1. Pregunta y comparación principal

Se contrasta si, en esquemas ampliados a unas 100 tablas por base (nivel n100), el agente mínimo con estado explícito
del esquema (A-min-estado) reduce los *tokens* de entrada por turno frente al mismo agente sin estado (A-min) sin
perder exactitud de ejecución (*execution accuracy*, EX) en los turnos t ≥ 2 de SParC (*train*, grupo de confirmación).
Es la versión mínima de la comparación C frente a A de H1; el veredicto de H1 en SParC *dev* corresponde a sprints
posteriores.

## 2. Criterios de la compuerta (FR-012–FR-014)

| Criterio                 | Medida                                                                                   | Umbral                 |
|--------------------------|------------------------------------------------------------------------------------------|------------------------|
| Eficiencia               | Límite superior del IC 95 % de la razón de *tokens* de entrada por turno (A-min-estado / A-min), sumados sobre todas las llamadas del turno | < 0,70 (reducción ≥ 30 %) |
| No inferioridad          | Límite inferior del IC 95 % de ΔEX t ≥ 2 (A-min-estado − A-min)                          | > −2 pp (δ = 2 pp)     |
| G1(b) subesquema         | Turnos t ≥ 2 con todas las tablas necesarias en el subesquema de A-min-estado            | ≥ 95 %                 |
| Procedencia del estado   | Estado registrado = estado reconstruido desde el SQL predicho                            | 100 % de los turnos    |

Las dos primeras son desigualdades estrictas (en el borde, la compuerta falla). La compuerta se supera solo si se
cumplen los cuatro criterios; el informe (`arnes efficiency-gate`) da cada criterio con su valor y su resultado. Sin
segunda ronda (SC-004): si falla, el resultado se reporta tal cual. Análisis secundarios, sin veredicto: QM, IM, EX
por grupo de turno, coste por turno, llamadas por turno y correcciones.

## 3. Estadística

- **Unidad:** el diálogo. Razón de sumas de *tokens* y diferencia de proporciones agregadas (aciertos / turnos t ≥ 2)
  en puntos porcentuales.
- **Intervalos:** *bootstrap* pareado por diálogo, 10 000 remuestras, semilla 2026, percentiles al 95 %; la razón y
  ΔEX se calculan sobre las mismas remuestras (`scale/ratio.py`, `TokenRatioBootstrap`).
- **Tamaño de la muestra** (`resultados/compuerta/potencia_s4.json`, T034): con el ajuste en n100
  (`20261202-175141_A-min_train_s2026` y `20261202-175417_A-min-estado_train_s2026`; razón 0,3470 con SE 0,0051;
  ΔEX +1,26 pp con SE 1,623; 225 diálogos) y la capacidad restante del grupo de confirmación (829 diálogos), la potencia
  conjunta es 0,850 con n = 500 y 0,971 con n = 829; si la diferencia verdadera de EX fuera 0, 0,451 y 0,657. La
  autora fija **n = 829** (toda la capacidad restante), para proteger la condición de no inferioridad.

## 4. Muestra de confirmación

| Campo            | Valor                                                                                       |
|------------------|---------------------------------------------------------------------------------------------|
| Archivo          | `resultados/muestras/s4_confirmation_s2026_n829.json`                                       |
| SHA-256          | `016d06cd6b59a3d827b735dbcaa509f6d2ee4b6b8d4957d3a7c00548bccf4bea`                          |
| Orden            | `arnes sample --group confirmation --exclude resultados/muestras/s2_confirmation_s2026_n364.json --n 829 --seed 2026` |
| Grupos           | `resultados/muestras/s2_grupos_s2026.json` (`2d27fa65311a63a2e80f6c250077ff1ce875017b5a1d12dbbfa4a58736f23883`) |
| Contenido        | 829 diálogos, 72 bases, 2503 turnos (1674 con t ≥ 2); ningún diálogo de la confirmación de S2 ni de los grupos de ajuste o rescate |
| Raíz de datos    | `datos_externos/sparc_ampliado/n100` (`tables.json` `d063ea1bc78323958d50f869a46dea03988d0c7a4f8534c463dc430335127056`) |

**Referencias que el evaluador oficial no puntúa como correctas.** Con las referencias como predicciones, la muestra
da 99,6 % en QM y EX (2494/2503) tanto en la base original como en n100: 9 turnos en 7 diálogos fallan igual en ambas
(539 t2, 541 t1, 1169 t2, 1200 t2, 1308 t2, 1309 t2 y 1532 t1–t3), de modo que no proceden de la ampliación. Se
conservan en la muestra y se declaran: cuentan igual para las dos configuraciones y no sesgan la comparación pareada.
SParC *dev* no se usa.

## 5. Configuraciones congeladas

| Elemento                                   | Valor                                                              |
|--------------------------------------------|--------------------------------------------------------------------|
| `config/estado.toml`                       | `af272a65946a2a48613c45022cb70aae8d9013e9a0cf08355e7a22fb7b4b1161`  |
| `configs/prompts/a0.txt`                   | `c56fe4d1a27b7f970ef6f6258541459b50a5a53d20b5f9017d2aee7a541f0fe4`  |
| `configs/prompts/estado.txt`               | `5220b66e04e8bdf428872777a9ec92c7a15a5ba06be1c9dd65c9852445e29ab7`  |
| Huella del *prompt* registrada en el ajuste | A-min `38fceaa25da1…`; A-min-estado `6fbe39092cef…`                |
| Versiones                                  | A-min y A-min-estado «1»; langgraph 1.2.25                         |
| Parámetros                                 | θ = 2, d = 1, K = 3 candidatas léxicas (FR-010, T030), respaldo `full_schema`; una corrección como máximo |
| Entorno                                    | Python 3.12.15, sqlglot 30.36.0                                    |
| Código                                     | el commit de este registro previo                                  |

## 6. Modelo y ejecución

- **Modelo:** `gemini-2.5-flash-lite` (el del ajuste). Una sola ejecución por configuración; reanudar tras un corte de
  red o del límite de gasto no cuenta como otra.
- **Gasto:** estimación con `arnes estimate` sobre esta muestra en n100: A-min 2,016551 USD (cota superior 6,134696);
  A-min-estado 0,808566 USD (cota superior 3,718724). Límites fijados por la autora:
  4,00 USD para A-min y 1,75 USD para A-min-estado.

## 7. Si la compuerta falla

No hay rediseño ni segunda ronda en S4: el veredicto se anota en research.md (R12) y en la tesis tal como sale, y la
eficiencia del estado en esquemas grandes se reporta como no confirmada.
