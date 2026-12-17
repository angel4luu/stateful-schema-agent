# Registro previo del gate de A-min-estado-col en CoSQL ampliado (R21)

**Estado:** aprobado por la autora el 2026-12-04, con los límites de gasto del § 7. Va en un commit propio antes de cualquier ejecución. Desde
ese commit no cambian `config/estado_col.toml`, `config/precios.toml`, `src/schema_agent/configs/`,
`src/schema_agent/agentic/`, `src/schema_agent/posthoc/embeddings.py`, `src/schema_agent/scale/`, la raíz
`cosql_ampliado/n100`, la muestra ni `resultados/exploracion/r20/compuerta.py`. Las dos ejecuciones se lanzan con
`arnes run --prereg specs/005-esquemas-grandes/preregistro_r21.md`, y la compuerta rechaza las que no lleven esta misma
referencia.

## 1. Pregunta y encuadre

Se contrasta si A-min-estado-col reduce los *tokens* de entrada por turno frente a A-min sin perder exactitud de
ejecución (EX) en los turnos t ≥ 2, con esquemas de unas 100 tablas por base y en diálogos que no intervinieron ni en
la elección de la configuración ni en el diagnóstico de sus pérdidas.

**No es una segunda ronda de la compuerta de S4.** La compuerta de R12 evaluó A-min-estado y no se superó; ese veredicto
no cambia (`preregistro.md`, § 7). A-min-estado-col es una configuración nueva, construida después a partir del
análisis posterior declarado (R13–R18) y comprobada en R19 con muestras ya usadas en el diagnóstico. Este gate es su
primera prueba con registro previo en datos independientes. Si se supera, A-min-estado-col es la configuración del
estado con la que continúa la tesis (S5–S8); si no, continúa igualmente como la mejor variante disponible, con el
resultado declarado (§ 8). El veredicto de H1 sigue correspondiendo a S8, en SParC *dev*, que no se toca.

## 2. Datos: CoSQL train ampliado

- **Fuente:** CoSQL (Yu et al., EMNLP-IJCNLP 2019, DOI 10.18653/v1/D19-1204), licencia CC BY-SA 4.0 según la página del
  proyecto; partición *train* de la tarea de seguimiento del estado SQL (`sql_state_tracking/cosql_train.json`,
  `e8d063db374a…`; archivo descargado `cosql.zip`, `0d6fc424ea91…`). Los datos no se redistribuyen.
- **Relación con SParC:** mismas 140 bases que SParC *train*, idénticas byte a byte (`tables.json` y `.sqlite`); ninguna
  de las 20 bases de *dev*. Los diálogos son otros: recogidos con un mago de Oz entre usuarios y expertos en SQL. Solo
  169 de 7343 preguntas (2,3 %) coinciden literalmente con una de SParC.
- **Alcance:** la propuesta excluyó CoSQL como *benchmark* porque comparte las bases de SParC y no añadía escala de
  esquema (`propuesta_extendida.md`, § de alcance; `solicitud_modificacion.md`, punto 4). Aquí no se usa como
  *benchmark*: se amplía a 100 tablas y sirve solo como datos independientes para este gate. La evaluación de la tesis
  sigue siendo SParC.
- **Ampliación:** `arnes enlarge --level n100 --targets cosql`: mismo procedimiento, bases fuente (91), semilla 2026 y
  tope de 10 000 filas que n100; las 140 bases ampliadas son idénticas a las de SParC n100 y rescate. Raíz
  `datos_externos/cosql_ampliado/n100` (`tables.json` `4a1272de56ed…`). Las 7343 referencias dan el mismo resultado en
  la base original y en la ampliada (0 diferencias; 273 fallan igual en ambas).
- **Formato de entrada:** el oficial de la tarea. En unos 10 % de los turnos la pregunta incluye el intercambio de
  aclaración con el sistema, unido por « | »; ambas configuraciones reciben la misma entrada.

## 3. Muestra

| Campo | Valor |
|---|---|
| Archivo | `resultados/muestras/r21_cosql_s2026_n900.json` (`ee9518d44066…`) |
| Elegibles | `resultados/exploracion/r21/elegibles.json` (`40ea1ee10fda…`): diálogos de 2 o más turnos sin referencias que fallen en la base original; 1919 de 2159 (179 con referencia fallida y 64 de un turno fuera). Además, `puntuables.py` (`af975d072bc9…`; resultado `puntuables.json`, `d44837ae6580…`) puntúa cada referencia contra sí misma con el código oficial y excluye el diálogo si no termina en 120 s: solo el 202 (soccer_1, turno 1, `SELECT * FROM Player_Attributes WHERE overall_rating > 80`), en el que la comparación de resultados de test-suite-sql-eval no termina. Quedan 1918 |
| Selección | `resultados/exploracion/r21/muestra.py 900` (`250138eca21e…`): bases barajadas con la semilla 2026, diálogos barajados dentro de cada base, rondas de un diálogo por base, los 900 primeros |
| Contenido | 900 diálogos, 140 bases, 3087 turnos (2187 con t ≥ 2) |
| Referencias como predicciones | `arnes check-gold`: QM 99,8 % (3082/3087), IM 99,6 % (896/900), EX 99,8 % (3082/3087). Los 5 turnos que no puntúan tienen columnas cuyo nombre contiene «value» (`attribute_value`, `market_value`, `value_points`), que la evaluación oficial altera al sustituir «value» por «1» en la predicción; ocurre igual en SParC. Se conservan y cuentan igual para las dos configuraciones |

## 4. Criterios del gate (FR-014, sin cambios)

| Criterio               | Medida                                                                                     | Umbral                    |
|------------------------|--------------------------------------------------------------------------------------------|---------------------------|
| Eficiencia             | Límite superior del IC 95 % de la razón de *tokens* de entrada por turno (A-min-estado-col / A-min), sumados sobre todas las llamadas del turno | < 0,70 (reducción ≥ 30 %) |
| No inferioridad        | Límite inferior del IC 95 % de ΔEX t ≥ 2 (A-min-estado-col − A-min)                        | > −2 pp (δ = 2 pp)        |
| G1(b) subesquema       | Turnos t ≥ 2 con todas las tablas necesarias en el subesquema de A-min-estado-col          | ≥ 95 %                    |
| Procedencia del estado | Estado registrado = estado reconstruido desde el SQL predicho                              | 100 % de los turnos       |

Las dos primeras son desigualdades estrictas. Se supera solo si se cumplen las cuatro. Sin segunda ronda. Secundarios,
sin veredicto: QM, IM, EX por grupo de turno, coste por turno, turnos escalados al esquema completo, turnos con menos
columnas que la referencia y EX en los turnos con y sin aclaración.

## 5. Estadística

- **Unidad:** el diálogo; razón de sumas de *tokens* y diferencia de proporciones agregadas (aciertos / turnos t ≥ 2).
- **Intervalos:** *bootstrap* pareado por diálogo, 10 000 remuestras, semilla 2026, percentiles al 95 %
  (`TokenRatioBootstrap`), calculado con `resultados/exploracion/r20/compuerta.py` (`f3b0c0a02669…`) con una sola parte.
- **Potencia** (planificación; error típico escalado desde R19 agrupado, 0,585 pp con 3518 turnos t ≥ 2): con 2187
  turnos t ≥ 2, error típico ≈ 0,74 pp; la no inferioridad se cumple si la estimación es > −0,55 pp. Probabilidad de
  superarla: 0,77 / 0,92 / 0,98 si la diferencia verdadera es 0 / +0,5 / +1 pp. CoSQL puede tener otra variabilidad que
  SParC; la estimación de R19 puede estar sesgada al alza.

## 6. Configuraciones congeladas

| Elemento                     | Valor                                                                           |
|------------------------------|---------------------------------------------------------------------------------|
| A-min                        | la de R12; versión «1»; huella del *prompt* `38fceaa25da1…`                      |
| A-min-estado-col             | versión «1»; huella del *prompt* `624bee3ecf46…` (la de R18 y R19)               |
| `config/estado_col.toml`     | `1140026310d5cd718535151a18634b19dadf4d38b35693c0b998671a1befaa2c`               |
| `configs/prompts/a0.txt`     | `c56fe4d1a27b7f970ef6f6258541459b50a5a53d20b5f9017d2aee7a541f0fe4`               |
| `configs/prompts/estado.txt` | `5220b66e04e8bdf428872777a9ec92c7a15a5ba06be1c9dd65c9852445e29ab7`               |
| `config/precios.toml`        | `b1c4b5d8ff8dffb252cec9637febb78cc31070998b504fefb9b1a0ec38672359`               |
| Candidatas                   | *embeddings* `gemini-embedding-001`, 768 dimensiones; escalado a A-min completo si la primera consulta da error, agota el tiempo o devuelve 0 filas |
| Entorno                      | Python 3.12.15, sqlglot 30.36.0, langgraph 1.2.25                               |
| Código                       | el commit de este registro previo (incluye que `run` y `check-gold` lean los diálogos de `--data-root`) |

## 7. Modelo y ejecución

- **Modelo:** `gemini-2.5-flash-lite`, decodificación de R12 (temperatura 0). Una ejecución por configuración;
  reanudar tras un corte de red o del límite de gasto no cuenta como otra.
- **Gasto:** `arnes estimate` de A-min (cuenta de *tokens* sin coste): 2,496213 USD (cota superior 7,586168); en R12
  el gasto real fue 1,08 veces la estimación (≈ 2,70 USD). A-min-estado-col ≈ 0,5 × A-min según R19 (≈ 1,35 USD), más
  ≤ 0,05 USD de *embeddings*. Gasto esperado ≈ 4,1 USD. Límites fijados por la autora: **4,00 USD** para
  A-min y **2,00 USD** para A-min-estado-col (6,00 USD en total).

## 8. Resultado y consecuencias

- **Se supera:** A-min-estado-col queda como configuración del estado de la tesis, con un gate superado en datos
  independientes; se anota en research.md (R21) y en la tesis.
- **No se supera:** no hay más variantes ni otra ronda. A-min-estado-col continúa como la mejor variante disponible y
  la tesis lo declara: reducción de *tokens* confirmada y no inferioridad de EX no demostrada en este gate; la decisión
  sobre H1 queda para S8.
