# Research: 007-valores-ejemplos

Decisiones de la fase 0. Cada una declara su tipo (constitución 3.1.0, principio II). Las cifras son estimaciones de
planificación; las que entren en la tesis saldrán de los informes del sprint.

## R1. Banco de ejemplos (FR-001, FR-002) — Diseño de evaluación

- **Decisión:** el banco son los turnos de SParC *train* sin los 225 diálogos de `s2_tuning_s2026_n225.json` (2809
  diálogos, 8245 turnos, 130 bases; 10 de las 16 bases de la muestra solo aparecen en ella). Dos grupos: primeros turnos y turnos de seguimiento; cada seguimiento lleva la
  pregunta y el SQL de referencia de su turno anterior. La exclusión de la base del turno se aplica al recuperar, no al
  construir el banco, para que un mismo banco sirva al ajuste (SParC) y a la compuerta (CoSQL).
- **Razón:** imita SParC *dev*, cuyas bases no están en *train* (FR-002), y evita usar como ejemplo un diálogo cuyo
  resultado se mide en el ajuste. Como SParC y CoSQL comparten bases, excluir la base del turno impide también que un
  ejemplo comparta base con un diálogo de la compuerta.
- **Alternativas:** excluir solo el diálogo del turno (fuga de esquema y de valores de la misma base; no representa
  *dev*); incluir CoSQL *train* en el banco (mezcla los datos de la compuerta con los ejemplos).

## R2. Recuperación (FR-003, FR-008; Q2) — Ingeniería

- **Decisión:** similitud coseno entre vectores de `gemini-embedding-001` (768 dimensiones, la fuente de 005) con la
  tarea `SEMANTIC_SIMILARITY` en los dos lados, porque se comparan preguntas con preguntas. Texto: la pregunta en V1 y V2;
  «pregunta anterior | pregunta» en V3 para t ≥ 2 (en t = 1, la pregunta). Turno 1 → grupo de primeros turnos;
  t ≥ 2 → grupo de seguimientos. Desempate por (diálogo, turno). Variantes: V1 k = 3, V2 k = 6, V3 k = 3.
  En las ejecuciones (`run`, `estimate`), el *embedder* solo lee la caché: un texto sin vector lanza un error que pide
  ejecutar antes `fewshot-bank`, de modo que ninguna ejecución gasta en vectores fuera de la estimación (enmienda del
  análisis, 2026-12-09). Solo `fewshot-bank` llama a la API, con su propio límite.
- **Razón:** es la opción A aprobada (Q2). La pregunta es lo único que el sistema conoce antes de generar; el SQL de
  referencia del turno no se usa nunca (principio III).
- **Alternativas:** similitud léxica (sin coste, más débil con paráfrasis); recuperar por el esqueleto del SQL predicho
  (exige una generación previa: una llamada más por turno).

## R3. Forma del bloque (FR-004) — Ingeniería

- **Decisión:** un encabezado fijo (`Examples from other databases:`) y, por ejemplo, las líneas `Previous question:`,
  `Previous SQL:` (solo en seguimientos), `Question:` y `SQL:`. Orden creciente de parecido, de modo que el más parecido
  queda junto a la pregunta. El bloque se inserta antes de `Current question: `, el anclaje de 006.
- **Razón:** la lección de 006 es no añadir instrucciones; el encabezado solo dice de dónde vienen los ejemplos.
- **Alternativas:** ejemplos al principio del *prompt* (más lejos de la pregunta); incluir el esquema de la base de
  cada ejemplo (multiplica los *tokens*; con 100 tablas por base, inviable).

## R4. Búsqueda de valores (FR-005) — Ingeniería

- **Decisión:** `ValueFixer` lee el SQL con `sqlglot` (dialecto `sqlite`), tras pasar las cadenas entre comillas
  dobles a comillas simples como en `diseno.py`. Trata las comparaciones `=`, `!=`/`<>` e `IN` entre una columna y
  literales de texto. La tabla sale del alias o, sin calificador, de la única tabla del ámbito con esa columna; si hay
  varias, no se toca. Consulta de solo lectura con el límite de tiempo de `sql_exec`:
  `SELECT DISTINCT col FROM tabla WHERE lower(trim(col)) = lower(trim(?)) LIMIT 3`. Resultado: `exact` (sin cambio),
  `replaced` (un valor), `ambiguous` (varios), `no_match`, `no_table` o `unparseable`.
- **Razón:** la cota de valores incluye los errores solo por mayúsculas (`cota_pp.valores_mayusculas`); la regla es
  determinista y sin modelo, y lee las mismas bases que la ejecución.
- **Alternativas:** coincidencia aproximada (distancia de edición): más alcance, más riesgo de cambiar un literal
  correcto; dar al modelo una herramienta de búsqueda (S5, fuera de alcance).

## R5. Momento de la búsqueda de valores — Ingeniería

- **Decisión:** se aplica en el envoltorio al SQL de la generación, antes de que el flujo agéntico lo ejecute, y en la
  configuración externa al SQL de la corrección, si la hay. En Ag+E2 vale para el primer intento y para el respaldo
  (`A-min-ej{k}v`). El registro guarda los dos pasos.
- **Razón:** el flujo corrige ante un resultado vacío (`agentic/graph.py`), y un literal mal escrito suele dar un
  resultado vacío; corregirlo antes evita una corrección innecesaria.
- **Alternativas:** solo al SQL final (la corrección ya habría gastado una llamada por un literal).

## R6. Configuraciones (FR-007) — Diseño de evaluación

- **Decisión:** doce configuraciones con `sprint = "S4c"`: `A-min-ej{1,2,3}`, `A-min-estado-col-ej{1,2,3}` y las mismas
  con el sufijo `v` (búsqueda de valores). En Ag+E2 el respaldo (`full`) es `A-min-ej{k}[v]` y comparte la recuperación
  del turno. Huellas: la del *prompt* de la configuración envuelta más la de `ejemplos.txt` y la del banco.
- **Razón:** el nombre queda en `run.json` y en el registro previo, como en 006 (Complexity Tracking).
- **Alternativas:** opciones de CLI (descartadas en 006 por la reanudación).

## R7. Líneas base del ajuste (FR-013) — Diseño de evaluación

- **Decisión:** las de 006, R7: `20261202-175141_A-min_train_s2026` y `20261203-234615_A-min-estado-col_train_s2026`
  (muestra `s2_tuning_s2026_n225`, raíz n100, mismo modelo). El emparejamiento compara la huella de `tables.json`.
- **Razón:** solo se pagan las variantes.
- **Alternativas:** repetir las líneas base (gasto sin información nueva, con decodificación determinista).

## R8. Medidas de error (FR-011, FR-017) — Diseño de evaluación

- **Decisión:** `errors.py` lleva al código, tal cual, `clasificar` de `resultados/exploracion/fallos/fallos.py` (error de
  selección = categoría principal `seleccion`, con subesquema en Ag+E2 y sin él en Ag) y `enmascarar` de `diseno.py`
  (error de valores = misma estructura, otros literales). Una prueba reproduce los recuentos versionados de R21
  (`diseno.json`, `cotas_ag_e2_r21.n`) si los registros están en `runs/`.
- **Razón:** el criterio de la compuerta debe medir lo mismo que la cota que motivó la iteración.
- **Alternativas:** una regla nueva de selección (rompe la comparación con la cota).

## R9. Ajuste y reglas de decisión (FR-006, FR-008, FR-014) — Diseño de evaluación

- **Decisión:** orden de las ejecuciones, cada una con estimación y límite de la autora:
  1. V1, V2 y V3 con Ag+E2. Se elige la de mayor EX en t ≥ 2; empate dentro de 1 pp → menos *tokens* por turno.
  2. Si la ΔEX de la elegida es ≤ 0: regla R8 de 006; la autora decide entre la compuerta con n = 1018 o el cierre
     negativo sin compuerta. Si cierra, la ejecución con búsqueda de valores es opcional (decisión de la autora).
  3. Si no: la elegida con búsqueda de valores (`…-ej{k}v`); la búsqueda entra si su ΔEX en t ≥ 2 frente a la elegida
     sin ella es ≥ 0 (Q1).
  4. La configuración resultante con Ag (descriptivo) y el cálculo de potencia para fijar n.
- **Razón:** la misma secuencia que 006, con la medida de la búsqueda de valores aislada (Q1).
- **Alternativas:** ejecutar Ag con las tres variantes (duplica el gasto sin cambiar la elección, que se hace en Ag+E2).

## R10. Potencia y gasto (FR-016, FR-018) — Restricción

- **Decisión:** `PowerCalculator` de `gate/stats.py` con margen 2 pp, factor 2,80 y mínimo 200, sobre la varianza de
  las diferencias pareadas del ajuste; capacidad 1018 diálogos. Estimación de planificación:
  - vectores: banco y preguntas, < 0,1 USD (cota de `CachedEmbedder`);
  - ajuste: la línea base de Ag+E2 costó 0,334 USD (`resumen.json`); con unos cientos de *tokens* más por turno,
    ≈ 0,4 USD por variante; total ≈ 2,5 USD con la búsqueda de valores y Ag;
  - compuerta: ≈ 13 USD con n = 1018 y las cuatro configuraciones.
- **Razón:** la potencia de 006 ya mostró que n = 1018 detecta ≈ 2,55 pp; se recalcula con la varianza de este ajuste.
- **Alternativas:** fijar n sin el ajuste (contra FR-015).

## R11. Muestra y criterios de la compuerta (FR-015 a FR-017) — Diseño de evaluación

- **Decisión:** si hay compuerta, `resultados/exploracion/s4c/muestra.py` toma los diálogos elegibles de CoSQL *train*
  ampliado que siguen a los 900 de R21 en el mismo orden con semilla 2026 (el diseño de 006, no ejecutado) y escribe
  `s4c_cosql_s2026_n<N>.json` (solo índices). Componente: los ejemplos y, si entró, la búsqueda de valores (FR-017). Criterio: en Ag+E2, límite inferior del IC 95 % de la ΔEX en t ≥ 2 > 0 y
  menor proporción de turnos t ≥ 2 con EX = 0 y error de selección. `fewshot-gate` rechaza ejecuciones sin la
  referencia del registro previo.
- **Razón:** datos independientes de R21, que motivó la iteración; mismos criterios que la especificación.
- **Alternativas:** compuerta en SParC *dev* (reservado para S8).
