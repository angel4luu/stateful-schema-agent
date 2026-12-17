# Registro previo de la confirmación final de A-min-estado-col (S4, 005-esquemas-grandes, R20)

**Estado:** NO EJECUTADO. Decisión de la autora del 2026-12-04 (research.md, R20): *dev* se reserva para S8 y no se
ejecuta ninguna confirmación adicional en S4. Se conserva como borrador de referencia para S8; no vale como registro
previo. Texto original del borrador: Va en un commit propio antes de
cualquier ejecución. Desde ese commit no cambian `config/estado_col.toml`, `config/precios.toml`,
`src/schema_agent/configs/`, `src/schema_agent/agentic/`, `src/schema_agent/posthoc/embeddings.py`,
`src/schema_agent/scale/`, las tres raíces de datos, las tres muestras ni `resultados/exploracion/r20/compuerta.py`.
Las seis ejecuciones se lanzan con `arnes run --prereg specs/005-esquemas-grandes/preregistro_r20.md`, y la compuerta
rechaza las que no lleven esta misma referencia.

## 1. Pregunta y comparación principal

Se contrasta si, en esquemas ampliados a unas 100 tablas por base (n100), el agente mínimo con estado explícito del
esquema en su variante A-min-estado-col reduce los *tokens* de entrada por turno frente al mismo agente sin estado
(A-min) sin perder exactitud de ejecución (EX) en los turnos t ≥ 2, en datos que no se usaron ni para elegir la
configuración ni para diagnosticar sus pérdidas.

**Antecedentes.** La compuerta de R12 (A-min-estado, `preregistro.md`) no se superó y su veredicto no cambia. A partir
de ese resultado, el análisis posterior identificó dos causas de pérdida (tablas ausentes y columnas omitidas; R13–R17)
y la variante A-min-estado-col las corrige (R18). La comprobación previa de R19, en las muestras de confirmación y de
rescate, cumplió la regla fijada antes de ejecutarla. Esas muestras ya se habían usado en el diagnóstico, de modo que
R19 no sustituye a una compuerta: esta confirmación es la única que decide sobre A-min-estado-col.

## 2. Desviaciones declaradas respecto de la especificación

1. **Uso de SParC *dev*.** La especificación de 005 excluye *dev* (se reservaba para sprints posteriores). Se usa aquí
   porque es el único conjunto de diálogos con bases no vistas que queda sin tocar y porque, con solo los diálogos
   restantes de *train*, la potencia sería insuficiente (§ 3). Ninguna decisión de diseño ni de ajuste se tomó con
   *dev*. Consecuencia: *dev* deja de estar disponible como conjunto intacto para sprints posteriores; se declara como
   limitación.
2. **Diálogos de 2 turnos de *train*.** El criterio de muestreo de S2 (R6) tomaba diálogos de 3 o más turnos; todos esos
   ya se usaron. Los diálogos de *train* que no están en ninguna muestra anterior son de 2 turnos (solo aportan su
   turno 2 a la medida t ≥ 2). Se incluyen y se informa el resultado por parte (§ 4).

## 3. Criterios de la compuerta (FR-014, sin cambios)

| Criterio               | Medida                                                                                       | Umbral                    |
|------------------------|----------------------------------------------------------------------------------------------|---------------------------|
| Eficiencia             | Límite superior del IC 95 % de la razón de *tokens* de entrada por turno (A-min-estado-col / A-min), sumados sobre todas las llamadas del turno | < 0,70 (reducción ≥ 30 %) |
| No inferioridad        | Límite inferior del IC 95 % de ΔEX t ≥ 2 (A-min-estado-col − A-min)                          | > −2 pp (δ = 2 pp)        |
| G1(b) subesquema       | Turnos t ≥ 2 con todas las tablas necesarias en el subesquema de A-min-estado-col            | ≥ 95 %                    |
| Procedencia del estado | Estado registrado = estado reconstruido desde el SQL predicho                                | 100 % de los turnos       |

Las dos primeras son desigualdades estrictas. Se supera solo si se cumplen los cuatro criterios en el **conjunto
agrupado de las tres partes**. Sin segunda ronda: si falla, el resultado se reporta tal cual (§ 8). Secundarios, sin
veredicto: cada parte por separado, QM, IM, EX por grupo de turno, coste por turno, turnos escalados al esquema
completo y porcentaje de turnos con menos columnas que la referencia.

## 4. Estadística

- **Unidad:** el diálogo. Razón de sumas de *tokens* y diferencia de proporciones agregadas (aciertos / turnos t ≥ 2).
- **Intervalos:** *bootstrap* pareado por diálogo, 10 000 remuestras, semilla 2026, percentiles al 95 %, razón y ΔEX
  sobre las mismas remuestras (`TokenRatioBootstrap`). Las tres partes se agrupan en una sola población de diálogos;
  como *dev* y *train* comparten índices, cada parte se desplaza a su propio rango antes de agrupar.
- **Cálculo:** `resultados/exploracion/r20/compuerta.py`, congelado con este registro (probado antes en las ejecuciones
  de R19, sin valor de veredicto).
- **Potencia** (planificación; error típico escalado desde R19 agrupado, 0,585 pp con 3518 turnos t ≥ 2): con 1571
  turnos t ≥ 2, error típico ≈ 0,88 pp; la no inferioridad se cumple si la estimación es > −0,28 pp. Probabilidad de
  superarla: 0,63 si la diferencia verdadera es 0; 0,81 si es +0,5 pp; 0,93 si es +1,0 pp. La eficiencia tiene margen
  amplio (razón 0,49 en R19, error típico ≈ 0,011). La estimación de R19 puede estar sesgada al alza.

## 5. Muestras y raíces de datos

| Parte | Archivo (`resultados/muestras/`) | SHA-256 | Diálogos | Turnos (t ≥ 2) | Raíz de datos (`datos_externos/`) y `tables.json` |
|---|---|---|---|---|---|
| dev | `r20_dev_s2026_n422.json` | `ce2fe5119e75…` | 422 (20 bases) | 1203 (781) | `sparc_ampliado_dev/n100` · `53d705a67c62…` |
| resto | `r20_resto_s2026_n508.json` | `e93cd5337018…` | 508 | 1016 (508) | `sparc_ampliado/n100` · `d063ea1bc783…` |
| resto rescate | `r20_resto_rescate_s2026_n282.json` | `e506229f135f…` | 282 | 564 (282) | `sparc_ampliado_rescate/n100` · `ce1d6ba972f6…` |
| **Total** | | | **1212** | **2783 (1571)** | |

- Muestras escritas por `resultados/exploracion/r20/muestras.py` (deterministas, sin azar): *dev* completo con 2 o más
  turnos; *train* de 2 o más turnos fuera de toda muestra anterior, separado por la raíz que le corresponde según
  `s2_grupos_s2026.json` (`2d27fa65311a…`).
- La raíz de *dev* se construyó con `arnes enlarge --level n100 --targets dev`: mismas bases fuente que n100 (91 bases de
  los grupos de ajuste y confirmación), semilla 2026, tope de 10 000 filas; 1919 tablas de distracción.
- **Referencias.** `arnes enlarge` comprueba que el SQL de referencia de *dev* da el mismo resultado en la base original
  y en la ampliada: 1203 turnos, 0 diferencias, 4 que fallan igual en ambas. Con las referencias como predicciones:
  *dev* EX 99,9 % (1202/1203); resto EX 99,4 % (1010/1016); resto rescate EX 100 % (564/564). Se conservan y cuentan igual
  para las dos configuraciones.

## 6. Configuraciones congeladas

| Elemento                         | Valor                                                                          |
|----------------------------------|--------------------------------------------------------------------------------|
| A-min                            | la de R12; versión «1»; huella del *prompt* `38fceaa25da1…`                     |
| A-min-estado-col                 | versión «1»; huella del *prompt* `624bee3ecf46…` (la de R19)                    |
| `config/estado_col.toml`         | `1140026310d5cd718535151a18634b19dadf4d38b35693c0b998671a1befaa2c`              |
| `configs/prompts/a0.txt`         | `c56fe4d1a27b7f970ef6f6258541459b50a5a53d20b5f9017d2aee7a541f0fe4`              |
| `configs/prompts/estado.txt`     | `5220b66e04e8bdf428872777a9ec92c7a15a5ba06be1c9dd65c9852445e29ab7`              |
| `config/precios.toml`            | `b1c4b5d8ff8dffb252cec9637febb78cc31070998b504fefb9b1a0ec38672359`              |
| Candidatas                       | *embeddings* `gemini-embedding-001`, 768 dimensiones; escalado a A-min completo si la primera consulta da error, agota el tiempo o devuelve 0 filas |
| Cálculo de la compuerta          | `resultados/exploracion/r20/compuerta.py` `f3b0c0a02669…`                       |
| Entorno                          | Python 3.12.15, sqlglot 30.36.0, langgraph 1.2.25                              |
| Código                           | el commit de este registro previo                                              |

## 7. Modelo y ejecución

- **Modelo:** `gemini-2.5-flash-lite`, decodificación de R12 (temperatura 0). Una ejecución por configuración y parte
  (seis en total); reanudar tras un corte de red o del límite de gasto no cuenta como otra.
- **Gasto:** `arnes estimate` de A-min (cuenta de *tokens* sin coste): *dev* 0,990542 USD (cota superior 2,992785),
  resto 0,823524 (2,503097), resto rescate 0,441759 (1,365098); total 2,26 USD. En R12 el gasto real fue 1,08 veces la
  estimación. A-min-estado-col ≈ 0,5 × A-min según R19 (≈ 1,2 USD), más ≤ 0,05 USD de *embeddings* por ejecución.
  Gasto esperado ≈ 3,7 USD. Límites propuestos (USD), a fijar por la autora:

  | Parte | A-min | A-min-estado-col |
  |---|---|---|
  | dev | 1,60 | 0,85 |
  | resto | 1,35 | 0,70 |
  | resto rescate | 0,75 | 0,40 |
  | **Total** | **3,70** | **1,95** |

## 8. Si la compuerta falla

No hay más variantes ni otra ronda en S4. El veredicto se anota en research.md (R20) y en la tesis tal como sale; H1 se
informa como compromiso entre eficiencia y exactitud (reducción de *tokens* confirmada; no inferioridad de EX no
demostrada), con R12–R19 como análisis posterior declarado.
