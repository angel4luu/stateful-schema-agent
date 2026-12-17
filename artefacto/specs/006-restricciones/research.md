# Research: 006-restricciones (sprint S4b, MVP-4)

Fase 0 de `speckit-plan`. Cada decisión es de tipo «Ingeniería» (principio II) salvo que se indique otro. Las cifras de
coste y potencia de este documento son **estimaciones de planificación**. Las cifras que se citen en la tesis las
calculan el arnés (`arnes estimate`, `arnes inherit-power`) y `cifras_s4b.py`.

## R1. El módulo envuelve la configuración de una llamada, no el grafo

- **Decisión:** un envoltorio `InheritWrapper` cumple el protocolo `SingleCallConfig` que ya usan `AgenticConfig` y
  `AMinStateEscalation`. Envuelve A0 (Ag) o `_CMinWith` (Ag+E2) y añade al *prompt* de generación la sección del
  módulo. El grafo de 004, la corrección y el respaldo no cambian.
- **Razón:**
  - FR-005 y SC-002 exigen que la única diferencia sea el módulo. Envolver la pieza que construye el *prompt* deja
    intactos la ejecución, la corrección y el escalado.
  - La corrección reutiliza `build_prompt` del envoltorio, de modo que también ve la decisión, igual que ve el bloque
    de estado en Ag+E2.
- **Alternativas:**
  - Un nodo nuevo en el grafo de LangGraph: cambia `agentic/graph.py`, que está congelado, y no llega al respaldo de
    Ag+E2, que no usa el grafo para su primer intento.
  - Plantillas nuevas copiadas de `a0.txt` y `estado.txt`: duplicaría texto congelado, y una diferencia accidental
    rompería SC-002.

## R2. Enumeración de restricciones sin modelo (FR-001)

- **Decisión:**
  1. **Analizable** significa lo mismo que en el estado: `SqlElementExtractor(schema).extract(sql).parse_status is
     OK`. Si no lo es, la enumeración devuelve `unparseable` (o `empty`) y el módulo no se aplica (FR-003).
  2. Sobre el árbol de `sqlglot` (dialecto `sqlite`), en el `SELECT` de nivel superior y, en una operación de conjuntos,
     en cada rama, se enumeran en este orden:
     - `table`: cada tabla de FROM y JOIN (sin alias);
     - `condition`: cada conjunción de primer nivel de WHERE, y aparte las de HAVING (una conjunción con OR o con una
       subconsulta es una sola restricción);
     - `group`: la cláusula GROUP BY completa;
     - `order`: ORDER BY junto con LIMIT;
     - `select`: la lista de columnas seleccionadas completa.
  3. El texto de cada restricción es el SQL de `sqlglot` del nodo, sin alias de tabla. Los identificadores son
     `C1…Cn` en el orden anterior, con el prefijo de rama (`R1.C2`) solo si hay operación de conjuntos.
  4. Las subconsultas no se descomponen: forman parte de la condición que las contiene (caso límite de la
     especificación).
- **Razón:**
  - Son las clases que usan las reglas de herencia (tablas y condiciones, R22) y las del análisis de fallos
    (selección, agrupación y orden).
  - Agrupar GROUP BY, ORDER BY + LIMIT y SELECT en una restricción cada uno mantiene la lista corta: la mediana del
    SQL de SParC tiene pocas tablas y condiciones, y la decisión del modelo es más fiable con pocas líneas.
- **Tipo:** Innovador (la lista por restricción) + Ingeniería (el analizador).
- **Alternativas:**
  - Reutilizar los elementos del estado (`Elements`): pierden la estructura de la condición (operador y literal
    quedan separados) y no tienen la cláusula ORDER/LIMIT.
  - Una restricción por columna seleccionada: alarga la lista sin un error asociado en el análisis de fallos.

## R3. Huellas y regresión de las configuraciones congeladas (SC-002)

- **Decisión:**
  - `prompt_sha256` de una configuración con módulo = SHA-256 de la huella de la configuración envuelta más las de los
    textos del módulo usados por la variante (`decision.txt` si hay llamada aparte y `seccion_v{k}.txt`).
  - `params_sha256` es el de la configuración envuelta.
  - Una prueba de regresión construye A-min y A-min-estado-col antes y después de importar `inherit` y comprueba que
    sus *prompts* y huellas no cambian.
  - Otra prueba comprueba que, sin la sección, el *prompt* del envoltorio es idéntico al de la configuración envuelta.
- **Razón:** SC-002 se verifica con las huellas, no con una lectura del código.

## R4. Variantes V1–V3 (FR-006)

| Variante | Llamada de decisión | Sección en la generación | Instrucción final |
|---|---|---|---|
| V1 | Aparte (`decision.txt`) | Decisión por restricción + «edit the previous SQL: keep…, remove…, change…» | Sin cambios |
| V2 | Integrada | Lista `C1…Cn` + «decide for each… then edit the previous SQL» | Líneas de decisión y luego el SQL en ```sql |
| V3 | Aparte (`decision.txt`) | Decisión por restricción como contexto, sin instrucción de editar | Sin cambios |

- **Decisión:**
  - V1 y V3 comparten la llamada y el parser; solo cambia la sección.
  - En V2 la decisión se analiza en la misma respuesta. Si no es válida, el SQL de esa respuesta se conserva, la
    decisión se marca inválida y cuenta como fallo del módulo; no se repite la generación.
- **Razón:**
  - Es la interpretación de FR-003 para V2: repetir la generación sin módulo añadiría una llamada que V2 no tiene por
    diseño y sesgaría su comparación de *tokens*.
  - Aprobado por la autora (2026-12-08); se declara en el registro previo si V2 resulta elegida.
- **Tipo:** Diseño de evaluación.
- **Alternativas:** cuatro variantes (2 × 2 con «integrada sin edición»): FR-006 limita el ajuste a tres.

## R5. Decisión: entrada, formato y validez

- **Decisión:**
  - **Entrada:** preguntas anteriores numeradas, SQL previo, pregunta actual y lista `Cn: <tipo> <texto>`, sin
    esquema.
  - **Respuesta:** una línea por restricción, `Cn: keep`, `Cn: drop` o `Cn: change: <nuevo texto>`, y nada más.
  - **Validez:** el parser tolera espacios, mayúsculas y bloques de código, y exige exactamente un identificador
    válido por restricción. Si la respuesta no es válida, el turno sigue sin módulo (FR-003). El registro guarda la
    respuesta en bruto y el motivo.
- **Razón:** sin esquema, la llamada cuesta del orden de cientos de *tokens* (R9). La decisión sobre si una condición
  sigue depende de la pregunta y del SQL previo, no de las tablas no usadas.
- **Alternativas:** JSON estructurado. La salida en JSON de Gemini es posible, pero cambiaría el cliente de 001, y el
  formato por líneas es más corto.

## R6. Ag+E2: una decisión por turno, compartida con el respaldo (caso límite de la especificación)

- **Decisión:**
  - El envoltorio guarda la decisión en una caché por la huella de la entrada sin el esquema: `db_id`, turno,
    preguntas anteriores, SQL previos y pregunta actual.
  - El primer intento (subesquema) y el respaldo (A-min con el módulo, esquema completo) comparten el envoltorio, de
    modo que la segunda vez se lee de la caché.
  - El registro guarda la decisión una vez, en `details.inherit`, y marca `reused` en el respaldo.
- **Razón:**
  - La decisión no depende del esquema.
  - Repetirla añadiría coste y podría dar otra decisión en el mismo turno.
  - La estimación (`arnes estimate`) llama a `build_prompt` sin el modelo: en V1 y V3 usa la cota de la sección con
    una decisión de longitud máxima (todas las restricciones con `change`).

## R7. Ajuste (FR-006, FR-010)

- **Decisión:**
  - Muestra: `s2_tuning_s2026_n225.json` en la raíz n100 de SParC *train*.
  - Ejecuciones sin módulo: se reutilizan las ya hechas y completas, con el mismo modelo y la misma raíz:
    - A-min: `20261202-175141_A-min_train_s2026`;
    - A-min-estado-col: `20261203-234615_A-min-estado-col_train_s2026`.
  - Se ejecutan `A-min-estado-col-r1`, `-r2` y `-r3`. Se elige la variante de mayor EX en t ≥ 2 y, ante un empate
    dentro de 1 pp, la de menos *tokens* de entrada por turno. Después se ejecuta `A-min-r{k}` con la elegida.
  - El informe (`arnes inherit-report`) da las medidas de FR-008 y FR-009 por variante.
- **Razón:**
  - Las configuraciones sin módulo no han cambiado desde esas ejecuciones; con temperatura 0, volver a ejecutarlas solo
    repetiría el gasto.
  - El ajuste es exploratorio, de modo que una pequeña variación del servicio entre fechas no cambia ningún veredicto;
    se declara en el informe.
- **Tipo:** Diseño de evaluación.
- **Alternativas:** volver a ejecutar las dos líneas base el mismo día (≈ 1 USD más, sin cambio de veredicto).

## R8. Datos y tamaño de la compuerta (FR-011, FR-012)

- **Decisión:**
  - **Muestra.** `resultados/exploracion/s4b/muestra.py N` reproduce el orden de R21: los mismos elegibles y
    puntuables, bases barajadas con la semilla 2026, diálogos barajados dentro de cada base y rondas de un diálogo por
    base. Toma los diálogos siguientes a los 900 de R21 y comprueba que ninguno está en `r21_cosql_s2026_n900.json`.
    La capacidad es de 1018 diálogos (1918 puntuables menos 900).
  - **Tamaño.** `arnes inherit-power` usa el error típico de la ΔEX en t ≥ 2 de Ag+E2 en el ajuste, reescalado por
    diálogos como en S2 y S4 (`gate/stats.py`: factor 2,80 para potencia 80 % y α 5 % bilateral). El objetivo es el
    margen de H1 (2 pp), no la ΔEX del ajuste: esta es la mayor de tres variantes y está inflada por la selección. n es
    el menor tamaño cuya diferencia mínima detectable es ≤ 2 pp, con un mínimo de 200; si ni con n = 1018 se alcanza,
    n = 1018. El registro previo escribe la diferencia mínima detectable con el n elegido (enmienda del análisis,
    2026-12-08).
  - **Ajuste sin efecto.** Si la ΔEX de Ag+E2 en el ajuste es ≤ 0 con todas las variantes, la autora decide entre
    ejecutar la compuerta con n = 1018 o cerrar la iteración como negativa sin gastar la compuerta. **(Punto para la
    autora al cerrar US2.)**
- **Razón:**
  - Continuar el orden de R21 hace la muestra reproducible con el mismo código y garantiza la exclusión.
  - La regla de tamaño es la de 005 adaptada a un criterio de superioridad (límite inferior > 0).
- **Tipo:** Diseño de evaluación.

## R9. Coste (FR-014)

Estimaciones de planificación a partir de lo gastado en 005:
- Ajuste n225 n100: A-min 0,69 USD; A-min-estado-col 0,33 USD.
- R21 n900 CoSQL: A-min 2,79 USD; A-min-estado-col 1,45 USD.

El módulo añade, por turno t ≥ 2, una llamada de unos cientos de *tokens* (V1, V3) o una sección más corta (V2), frente a
miles de *tokens* de esquema en la generación.

| Lote | Ejecuciones | Estimación | Límite propuesto |
|---|---|---|---|
| Ajuste | 3 variantes × Ag+E2 + 1 × Ag (n225) | ≈ 1,2 + 0,8 = 2 USD | 3 USD en total, por ejecución 0,6 (Ag+E2) y 1,2 (Ag) |
| Compuerta | 4 configuraciones × n ≤ 1018 (CoSQL) | ≈ 3,2 + 1,7 + 3,5 + 1,9 ≈ 10 USD con n = 1018 | Lo fija la autora con `arnes estimate` antes del registro previo |

Cada ejecución lleva `--budget-usd` y la reserva por turno de `_reserve`, ampliada con la cota de la llamada de
decisión: ningún turno queda a medias.

## R10. Medidas de herencia en el código (FR-008, FR-013)

- **Decisión:**
  - `heritage.py` lleva al código, sin cambios de regla:
    - `overinherited(record)`: la regla de R22 (`resultados/exploracion/r21/sobreherencia.py`, `inherited`), con
      tablas y condiciones de WHERE por expresión regular;
    - `underinherited(record)`: la regla de `diseno.py`, en la que la referencia conserva una condición de la
      referencia anterior y la predicción no la tiene.
  - La medida de la compuerta es la proporción de turnos t ≥ 2 con EX = 0 y al menos una de las dos herencias (unión:
    un turno con las dos cuenta una vez), por configuración; se informan también las dos por separado. Ambas se miden con las mismas reglas con y sin módulo.
  - Una prueba reproduce, sobre los registros de R21, los recuentos versionados en `sobreherencia.json` y
    `diseno.json` cuando los registros existen en `runs/`.
- **Razón:**
  - Las reglas que motivaron la iteración son las que la juzgan, sin reajustarlas.
  - Su sesgo (no ven subconsultas) afecta por igual a los dos brazos del contraste.
- **Tipo:** Diseño de evaluación.
- **Alternativas:** reglas nuevas con el árbol de `sqlglot`. Serían más precisas, pero cambiarían la medida después de
  ver los errores; quedan, si acaso, como análisis *post hoc* etiquetado.
