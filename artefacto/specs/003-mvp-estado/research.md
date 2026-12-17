# Research: Prueba de concepto del estado explícito del esquema, con compuerta

Fase 0 del plan. Cada decisión es de tipo «Ingeniería» (principio II) salvo que se indique otro. Las cifras marcadas
«medición del plan» proceden de *scripts* exploratorios ejecutados el 2026-12-01 (sin coste de API); las cifras que se
citan en la tesis las vuelve a producir un *script* versionado (SC-002, tarea de validación del analizador).

## R1. Analizador de SQL (FR-007, SC-002)

- **Decisión:** `sqlglot` (licencia MIT, versión fijada en `uv.lock`) con dialecto SQLite y calificación de columnas
  contra el esquema de la base (`qualify` con validación), precedido de una normalización: los literales entre comillas
  dobles (`"john dorian"`), habituales en SParC, se convierten en literales entre comillas simples salvo que coincidan
  con un nombre de tabla o columna de la base. Identificadores en minúsculas.
- **Razón (medición del plan):** sobre los 9025 SQL de referencia de *train*, `sqlglot` con la normalización analiza y
  califica 9012 (99,86 %; sin la normalización, 7322, porque toma los literales entre comillas dobles por columnas). El
  analizador oficial (`process_sql.get_sql`) analiza el 100 % de las referencias, pero solo 57 de las 66 consultas
  producidas por P v2 en la ejecución oficial de S1, frente a 65 de 66 con `sqlglot`. El estado se construye con SQL
  predicho, de modo que un analizador estricto dejaría el estado sin actualizar en uno de cada siete turnos (FR-008).
- **Alternativas descartadas:** `process_sql` (estricto con el SQL predicho: alias, `INNER JOIN`); `sqlparse` (no
  construye un árbol con ámbitos ni resuelve alias); un analizador propio (coste y riesgo sin ventaja).
- **Particularidad declarada:** las métricas siguen usando el código oficial; `sqlglot` solo alimenta el estado y G1.

## R2. Extracción de elementos de un SQL

- **Decisión:** sobre el árbol calificado, por cada `SELECT` (incluidas subconsultas y operandos de `UNION`,
  `INTERSECT`, `EXCEPT`):
  - **Tablas:** las de `FROM` y `JOIN`, con los alias resueltos al nombre real.
  - **Columnas con rol:** `select` (en la lista de `SELECT`, también dentro de agregados), `filter` (`WHERE`, `HAVING`),
    `group` (`GROUP BY`), `order` (`ORDER BY`). Una columna puede tener varios roles. `*` no es columna. Las columnas
    de las condiciones `ON` solo se registran como unión.
  - **Valores de filtro:** predicados `columna op literal` (`=`, `!=`, `<`, `>`, `<=`, `>=`, `LIKE`, `IN` con lista
    de literales, `BETWEEN`), con el literal normalizado (texto sin comillas; números como texto canónico). Una
    comparación con una subconsulta no produce valor.
  - **Uniones:** cada igualdad de `ON` entre columnas de dos tablas, como par no ordenado y canónico
    (`a.x = b.y` con `a.x` < `b.y` lexicográficamente).
  - **Límite conocido (revisión de T043, diferido):** las uniones implícitas por coma (`FROM a, b WHERE a.x = b.y`) no
    se registran como unión (la igualdad queda como dos columnas con rol `filter`). No aparecen en ninguna de las 9025
    consultas de referencia de *train*, así que no afectan a G1; se revisan en la implementación completa.
- **Identidad de un elemento:** tabla por nombre; columna por `tabla.columna`; valor por (`tabla.columna`, operador,
  literal); unión por el par canónico. La misma función produce los «elementos necesarios» del SQL de referencia, solo
  fuera de línea (G1).
- **Razón:** son los campos del modelo de datos de 001 («Definición del estado explícito del esquema»).

## R3. Estado y transiciones (FR-006, FR-008, FR-021)

- **Decisión:** el estado del turno t es una función pura de la secuencia de SQL predichos 1..t−1 que el arnés ya
  entrega en `TurnInput.previous_predicted_sql`: se parte del estado vacío y se aplica la transición de 001 a cada SQL.
  Orden dentro de una transición: (1) si el SQL no se analiza, el estado no cambia y se registra `unparseable`;
  (2) si el estado no está vacío y no comparte ninguna tabla con el SQL, **reinicio** (se retira todo lo que no aparece
  en el SQL); (3) **añadir** (origen = turno, edad 0) y **conservar** (edad 0; los roles de la columna pasan a ser los
  del SQL); (4) **envejecer** (edad + 1) lo que no aparece; (5) **retirar** lo que tenga edad > θ. Las columnas, los
  valores y las uniones cuyas tablas se retiran se retiran con ellas (invariante de 001).
- **Razón:** recalcular desde el historial hace que la reanudación a mitad de diálogo (FR-021, aplazado de T063)
  reconstruya el mismo estado sin estado interno mutable y sin llamadas; el coste (decenas de análisis por turno) es
  despreciable. La misma entrada produce el mismo estado y la misma traza (SC-001).
- **B1-min:** usa la misma extracción sobre SQL_t−1 solo (sin origen ni edad); con SQL_t−1 no analizable, bloque vacío.
- **SQL que falla al ejecutarse:** actualiza el estado (aclaración del 2026-12-01). El estado no necesita el resultado
  de la ejecución; el error figura en el registro del turno anterior.

## R4. Representación para el modelo (iteración 0 del ajuste)

- **Decisión:** plantillas en `configs/prompts/`, versionadas por huella:
  - `a0.txt`: el texto de `p.txt` (v2) línea a línea, sin cambios, con una sección insertada tras las preguntas
    anteriores: «SQL query predicted for the previous question:» seguida de SQL_t−1 o `(none)`.
  - `estado.txt` (B1-min, B2-min, C-min): `a0.txt` + un bloque «Schema elements used earlier in this conversation» con
    una línea de instrucción («Reuse them when the current question refers back to earlier results; drop them
    otherwise.») y cuatro listas fijas: `Tables`, `Columns` (con roles), `Filter values`, `Joins`. En B2-min y C-min
    cada elemento lleva `(from turn k, unused for a turns)`; en B1-min, no. Orden de menor a mayor edad y, a igual edad,
    alfabético.
  - **Subesquema activo primero y marcado** (FR-003): las `CREATE TABLE` de las tablas del bloque van primero, con el
    comentario `-- active in this conversation`; el resto, en su orden habitual. Se aplica igual en B1-min (con las
    tablas de SQL_t−1), para que B1-min y B2-min solo difieran en la memoria (D1; 001 marca los elementos arrastrados
    también en B1).
- **Turno 1 o bloque vacío:** el bloque se omite y el *prompt* coincide con el de A0.
- **Razón:** formato fijo y legible, mismo bloque en B1, B2 y C (001: «el mismo en la vinculación y en la
  restricción»); lo que el ajuste puede cambiar (representación, instrucción, campos, θ) queda en parámetros.

## R5. Restricción del esquema en C-min (FR-004)

- **Decisión:** el subesquema es un conjunto de tablas completas (todas sus columnas y claves), unión de:
  1. **estado:** tablas no retiradas del estado de B2-min;
  2. **vecinas:** tablas a distancia ≤ d por claves foráneas de las anteriores (d = 1 al empezar; ajuste: {1, 2});
  3. **candidatas léxicas:** las K tablas con más coincidencias (K = 3 al empezar; ajuste: {2, 3, 5}).
  Con el estado vacío (turno 1), esquema completo. **Respaldo** (iteración 0, `full_schema`): con estado el conjunto
  nunca queda vacío, porque contiene las tablas activas, así que este valor no añade tablas y el esquema completo solo
  aparece con el estado vacío; la alternativa `candidate_neighbours` añade siempre las vecinas de las candidatas.
  (Corrección de la revisión de T043: el comentario de `config/estado.toml`, «si el subesquema queda vacío», se lee
  así; no se edita porque su huella identifica los parámetros congelados.)
- **Coincidencia léxica:** la pregunta se pasa a minúsculas, se divide en palabras alfanuméricas, se retiran las
  palabras vacías de una lista fija en el código y se reduce el plural simple (`-s`, `-es`); después, en las palabras de
  más de 3 letras, una `-e` final se quita y una `-y` final pasa a `-i`, para que `course`/`courses` o
  `company`/`companies` coincidan (corrección de la revisión de T043); los nombres de tablas y
  columnas se dividen por `_` y por mayúsculas internas con la misma reducción. Una tabla puntúa 2 por cada palabra de
  su nombre presente en la pregunta y 1 por cada columna con alguna palabra presente (palabras de 3 o más letras);
  empates por nombre. Sin *embeddings* ni contenido de la base (decisión de la autora, 2026-12-01).
- **Registro:** cada tabla del subesquema guarda su origen (`state`, `neighbour`, `candidate`, `fallback`).
- **Razón:** restringir por tablas completas mantiene la representación `CREATE TABLE` de S1 (R8 de 002) y hace que
  G1(b) se mida por tablas, como pide el usuario del sprint.

## R6. Grupos de bases y muestras (FR-010, FR-014)

- **Decisión:** las 140 bases de *train* se ordenan por nombre y se barajan con `random.Random(2026)`; se asignan, en
  ese orden, al grupo de ajuste hasta reunir el 15 % de los diálogos de 4 o más turnos, al de confirmación hasta el
  55 % y el resto al de rescate (≈ 100, 375 y 205 de los 682 diálogos de 4 o más turnos; cifras definitivas en el
  archivo de grupos). Se excluyen los diálogos sin turnos.
- **Muestreo dentro de un grupo:** por rondas sobre las bases del grupo en el orden barajado, un diálogo por base y
  ronda, primero los de 4 o más turnos y después los de 3 (preferencia de la autora); así ningún diálogo se repite y las
  bases quedan equilibradas. Ajuste: n = 60. Confirmación: n del registro previo (≥ 200). Rescate: n igual al de
  confirmación, si hace falta.
- **Archivos:** `resultados/muestras/s2_grupos_s2026.json` (bases de cada grupo, huella de `train.json`) y una muestra
  por grupo con el formato de S1 más `group` y `criteria`.
- **Razón:** grupos fijados antes de ver ningún resultado; el rescate dispone de bases nunca usadas (FR-015).

## R7. Análisis estadístico de la compuerta (FR-017)

- **Unidad:** el diálogo. EX de una configuración en t ≥ 2 = aciertos / turnos t ≥ 2 de la muestra.
- **Intervalo de G2:** *bootstrap* pareado por diálogo: 10 000 remuestras con reemplazo de los diálogos (las mismas para
  las dos configuraciones), semilla 2026, diferencia de proporciones agregadas, intervalo de percentiles al 95 %.
- **G3:** estimaciones puntuales: IM(C-min) − IM(A0) ≥ −1 pp; por grupo de turno (2, 3, ≥ 4), EX(C-min) − EX(A0)
  ≥ −3 pp.
- **G4:** coste medio por turno (todos los turnos) a partir del coste registrado.
- **Tamaño de la confirmación (FR-014):** con los registros de C-min y A0 del ajuste congelado se estima por *bootstrap*
  el error típico de la diferencia, SE_aj, con n_aj diálogos; se supone SE(n) = SE_aj · √(n_aj / n) y se toma el menor
  n con 2,80 · SE(n) ≤ 3 pp (potencia del 80 %, α = 0,05 bilateral), con n ≥ 200 y n ≤ capacidad del grupo de
  confirmación. Se registran n, SE_aj y la diferencia mínima detectable 2,80 · SE(n).
- **Secundarios (SC-010):** las mismas diferencias e intervalos para B2-min − A0, C-min − B2-min y B2-min − B1-min, con
  QM, IM y EX.
- **Alternativas descartadas:** prueba de McNemar por turno (ignora la dependencia dentro del diálogo); *bootstrap* por
  turno (subestima la varianza).

## R8. G1 sin modelo

- **G1(a) corrección:** para cada diálogo de la muestra de confirmación, se construye el estado con los SQL de
  referencia 1..t−1 y se comprueba que contiene todo elemento necesario de SQL_t que apareció en SQL_t−j con
  j ≤ θ + 1 sin un reinicio posterior; debe dar 100 %.
- **Cobertura y margen con historial predicho:** con el estado registrado en cada turno de B2-min y C-min, se reporta
  la fracción de elementos heredados (necesarios en t y presentes en alguna referencia anterior) que el estado contiene
  y el **margen de recuperación**: turnos en que un elemento necesario falta en SQL_t−1 predicho y el estado lo
  conserva.
- **G1(b):** con el subesquema registrado de C-min, fracción de turnos t ≥ 2 en que contiene todas las tablas del SQL
  de referencia; ≥ 95 %.

## R9. Registro por turno (FR-022) y parámetros congelados

- **Decisión:** `ConfigOutput` gana un campo opcional `details` (dict, vacío por defecto, compatible con los registros
  de S1) con: `parse_status` del SQL previo, el bloque mostrado, el estado (B2-min, C-min), la traza de la última
  transición y, en C-min, las tablas del subesquema con su origen.
- **Parámetros del ajuste** en `config/estado.toml` (θ, variante de representación, instrucción, campos, d, K,
  respaldo), con huella; la versión de cada configuración y la huella de los parámetros y de la plantilla entran en
  `run.json`, y la reanudación exige que coincidan (como la huella del *prompt* en S1).

## R10. Catálogo de configuraciones de la interfaz (FR-020)

- **Decisión:** cada configuración declara `label`, `description` y `sprint` como atributos de clase; `configs.base`
  expone el catálogo (construidas + previstas, estas en una lista `PLANNED` del propio módulo), y `ui/views.py` lo lee
  en lugar de su lista `CONFIGS`. Las pestañas pasan a: P, A0, B1-min, B2-min, C-min y, desactivadas, R, A, B1, B2, C.

## R11. Registro previo (FR-014, SC-004)

- **Decisión:** `specs/003-mvp-estado/preregistro.md` (criterios G1–G4, umbrales, n con su cálculo, semilla del
  *bootstrap*, versiones y huellas congeladas, segundo modelo) se versiona en un commit propio junto con
  `config/estado.toml` congelado, el *script* de análisis y la muestra de confirmación. `arnes run` acepta
  `--prereg <ruta>`: comprueba que el archivo está versionado y sin cambios, y guarda su huella y el commit en
  `run.json`; `arnes gate` se niega a evaluar ejecuciones sin la misma referencia de registro previo.
- **Registro de ajuste:** sección «Registro de ajuste» al final de este archivo; cada iteración se anota y se versiona
  antes de su ejecución (SC-004).

## R12. Segundo modelo (FR-016)

- **Decisión:** lo elige la autora antes del registro previo, entre modelos estables de bajo coste; si es de otro
  proveedor, se añade un cliente en `llm/` con la misma interfaz y su precio en `config/precios.toml`. No bloquea el
  plan.
- **Elección (autora, 2026-12-01, T044):** `gemini-3.1-flash-lite`, estable, 0,25 USD por millón de *tokens* de
  entrada y 1,50 USD de salida (incluido el razonamiento), según la página oficial del modelo. Se descartó GPT-5.4 nano
  (otro proveedor) porque exigía un cliente nuevo antes del registro previo y su razonamiento oculto hace el coste
  menos previsible; la comparación entre proveedores queda para la implementación completa. Usa el cliente de Gemini
  existente, de modo que T052 no hace falta. Razonamiento en su valor por defecto («minimal»), sin configuración.

## R13. Coste previsto

- **Estimación orientativa:** con P a ≈ 0,004 USD por 66 turnos (S1), el ajuste (≈ 200 turnos × 4 configuraciones
  más 5 iteraciones parciales) y la confirmación (≈ 700–1300 turnos × 4 configuraciones, con dos modelos) quedan en
  el orden de 1 USD. Cada ejecución se estima antes con `arnes estimate` y la autora fija el límite (FR-011).

## R14. Diseño del código (decisión de la autora, 2026-12-01: orientación a objetos y buenas prácticas)

- **Decisión:** diseño orientado a objetos con un núcleo inmutable: objetos de valor inmutables para los datos
  (`@dataclass(frozen=True, slots=True)`), comportamiento en clases pequeñas detrás de interfaces (`typing.Protocol`)
  y, para lo que varía entre configuraciones, el patrón **Estrategia**; las configuraciones de estado comparten un
  **método plantilla**. Composición antes que herencia (como máximo dos niveles); dependencias inyectadas por
  constructor (cliente, parámetros, colaboradores), sin variables globales.
- **Paquetes y responsabilidades** (una responsabilidad por módulo):

  | Paquete | Clases | Responsabilidad |
  |---|---|---|
  | `data/schema.py` | `DbSchema` (objeto de valor: DDL, tablas, columnas, claves foráneas; `neighbours()`, `ddl_for()`) | Único módulo de esquema; sustituye a `SchemaDDL` conservando `.ddl` |
  | `state/` | `Elements`, `SqlElementExtractor`, `StateItem`, `SchemaState` (`apply()` devuelve un estado nuevo y su `Trace`), `StateTracker` (`replay(history)`), `StateRenderer` | El estado y su representación; sin dependencias de `context/` ni de `configs/` |
  | `context/` | `CandidateSource` (protocolo) y `LexicalCandidates`; `SchemaView` (protocolo) y `FullSchemaView`, `ActiveFirstSchemaView`, `RestrictedSchemaView` | Qué esquema ve el modelo; en S4 se añade `EmbeddingCandidates` sin tocar lo demás |
  | `configs/` | `A0`; `StatefulConfig` (plantilla abstracta) y `B1Min`, `B2Min`, `CMin` | Ensamblar *prompt* y llamada; cada subclase declara solo su vista de elementos y su vista del esquema |
  | `gate/` | `PairedBootstrap`, `PowerCalculator` (`stats.py`); `MechanismCheck` (`g1.py`); `TuningCriterion` (`tuning.py`); `GateEvaluator` (`report.py`) | Estadística pura separada de la lógica del protocolo |

- **La cadena del experimento en el código:** cada configuración de estado es una combinación de dos estrategias, de
  modo que la diferencia de un paso entre configuraciones es visible en la propia clase:

  | Configuración | Vista de elementos | Vista del esquema |
  |---|---|---|
  | `B1Min` | `CarryOverView` (SQL_t−1, sin memoria) | `ActiveFirstSchemaView` |
  | `B2Min` | `MemoryView` (`StateTracker`, con origen y edad) | `ActiveFirstSchemaView` |
  | `CMin` | `MemoryView` | `RestrictedSchemaView(LexicalCandidates)` |

- **Tipos:** anotaciones completas; `StrEnum` para roles (`Role`), tipos de elemento (`ItemKind`), origen de tabla
  (`TableOrigin`) y estado del análisis (`ParseStatus`); sin `dict` sin tipo en las interfaces públicas (`details` se
  construye con `to_dict()` de los objetos de valor).
- **Calidad automática:** `ruff` (*lint* y formato) y `mypy` en modo estricto para `state/`, `context/` y `gate/`, como
  dependencias de desarrollo; deben pasar en cada tarea de código y en la revisión previa al registro previo.
- **Pruebas:** una clase de prueba por clase de producción en `state/`, `context/` y `gate/`; las interfaces se prueban
  con dobles simples (p. ej., un `CandidateSource` fijo) para aislar cada estrategia.
- **Alternativas descartadas:** funciones sueltas (la autora pide orientación a objetos; además, las estrategias hacen
  explícita la ablación y la extensión de S4); una clase única con variantes por `if` (oculta la diferencia de un paso);
  herencia profunda entre B1, B2 y C (acopla configuraciones que deben poder cambiar por separado); objetos mutables
  para el estado (rompen la reproducibilidad y la reanudación).

## R15. Protocolo de ajuste verificable (análisis del 2026-12-01: C1, C2, E1)

- **Línea base de C (C0):** al congelar B, C-min se ejecuta de nuevo sobre la muestra de ajuste con los parámetros de B
  congelados; C0 es la referencia de las iteraciones de C y, si ninguna se conserva, la ejecución de C-min que usa
  `arnes power`. A0 no se repite: no cambia en todo el ajuste.
- **Registro de iteraciones:** `TuningCriterion` mantiene `resultados/ajuste/iteraciones.json` (identificador, etapa,
  commit de la anotación en este archivo, ejecuciones, criterio, decisión); rechaza una cuarta iteración de B, una tercera
  de C y cualquier iteración cuya anotación no esté versionada antes de la primera de sus ejecuciones.
- **Procedencia del estado (SC-003):** `GateEvaluator` reconstruye el estado de cada turno desde el SQL predicho
  registrado y exige que coincida con el estado registrado en `details`; el porcentaje (debe ser 100 %) va al informe.

## Registro de ajuste

*(Cada iteración se anota aquí antes de ejecutarse: fecha, configuración afectada, cambio, resultado esperado;
después, resultado obtenido y decisión.)*

### Iteración 0 (línea base, 2026-12-01)

- **Configuración:** `config/estado.toml` inicial (huella `1f0233de…`), `gemini-2.5-flash-lite`, muestra
  `s2_tuning_s2026_n60.json` (60 diálogos, 242 turnos, 182 con t ≥ 2). Sin cambio que anotar: es la referencia.
- **Ejecuciones:** `20261201-152745_A0`, `20261201-153148_B1-min`, `20261201-153554_B2-min`,
  `20261201-154114_C-min` (sufijo `_train_s2026`); gasto 0,066764 USD de un límite de 0,50 USD (0,125 USD por ejecución).
- **EX en t ≥ 2** (`arnes tuning-criterion` y registros de turno): A0 54,95 % (100/182); B1-min 58,79 % (107/182);
  B2-min 58,79 % (107/182); C-min 60,44 % (110/182), con G1(b) 97,80 % (178/182; umbral 95 %).
- **B1-min frente a B2-min:** el mismo total, pero no las mismas respuestas: el SQL difiere en 52 de 242 turnos y EX en
  12 (6 a favor de cada una).
- **Decisión:** ninguna (línea base). Referencia de las iteraciones de B: 58,79 % (B2-min). Registrada en
  `resultados/ajuste/iteraciones.json`.

### Análisis tras la iteración 0 (2026-12-01; antes de anotar B1)

- **Dependencia de la referencia** (`arnes gate --g1-only`, `reference_dependency` en
  `resultados/compuerta/g1_ajuste.json`): de 669 elementos heredados en t ≥ 2, 18 no están en SQL_{t−1} (10 de 182
  turnos) y todos se usaron por última vez 2 o 3 turnos antes (15 y 3), distancia que θ = 2 ya conserva. Aumentar θ no
  puede recuperar ningún elemento más en esta muestra; solo conservaría elementos más tiempo. Esto explica el empate de
  B1-min y B2-min: la memoria solo puede aportar en unos 10 turnos.
- **Origen de los fallos de B2-min** (registros de turno de `20261201-153554_B2-min`): con SQL_{t−1} correcto, 86 de 129
  turnos aciertan (43 fallos); con SQL_{t−1} incorrecto, 21 de 53 (32 fallos). El error dominante es la generación del
  turno actual; el segundo, el arrastre de una respuesta previa incorrecta.
- **Literatura** (referencias verificadas en `bib/`): Tummalapenta2026Memory compara ventanas de memoria de trabajo de 2
  y 5 turnos y halla un efecto pequeño y por lo general negativo, y que el contexto recuperado sesga al modelo aunque no
  sea correcto para el turno; Wang2021Tracking extrae los estados solo de la última consulta predicha; Zhou2026RoseSQL
  indica que la recencia por sí sola apenas mejora y pide al modelo evaluar la pertinencia del historial y no seguir la
  lógica previa cuando la pregunta es independiente.
- **Decisiones de la autora:** no aumentar θ; una sola iteración de B (B1, instrucción); después congelar B y pasar a C.

### Iteración B1 (anotada el 2026-12-01, antes de ejecutarse)

- **Configuraciones afectadas:** B1-min y B2-min (también C-min hereda el cambio al congelar B).
- **Cambio:** `instruction` de `config/estado.toml`, de «Reuse them when the current question refers back to earlier
  results; drop them otherwise.» a «These elements come from your own earlier answers and may be wrong. Reuse them only
  when the current question refers back to earlier results, and follow the current question if they conflict.»
- **Fundamento:** el bloque de estado procede del SQL predicho, no del de referencia; avisar de que puede ser erróneo y
  dar prioridad a la pregunta actual ataca el arrastre de errores (32 fallos tras un turno incorrecto), en la línea de
  Zhou2026RoseSQL y del sesgo hacia el contexto recuperado de Tummalapenta2026Memory.
- **Resultado esperado:** EX en t ≥ 2 de B2-min mayor que 58,79 %, por más aciertos tras un SQL_{t−1} incorrecto sin
  perder los que siguen a uno correcto. Se conserva solo si mejora estrictamente la referencia.
- **Resultado** (`arnes tuning-criterion`, ejecuciones `20261201-160316_B1-min` y `20261201-160727_B2-min`, huella de
  parámetros `af272a65…`; gasto 0,036024 USD): EX en t ≥ 2 de B2-min 61,54 % (112/182) frente a 58,79 % → **se
  conserva** (criterio estricto). B1-min baja a 54,95 % (100/182; antes 58,79 %).
- **Frente a lo esperado:** el mecanismo previsto no aparece. Tras un SQL_{t−1} incorrecto, B2-min acierta 19 de 49
  turnos (antes 21 de 53); la mejora viene de los turnos que siguen a uno correcto (93 de 133; antes 86 de 129) y de que
  haya menos turnos previos incorrectos. Con 182 turnos, una diferencia de 5 turnos en B2-min y de −7 en B1-min es
  compatible con la variación entre ejecuciones; la ganancia se toma como no concluyente y la confirmación decide.
- **Decisión:** se conserva la instrucción nueva y se congela B (una sola iteración de B, decisión de la autora). Nueva
  referencia de B: 61,54 %.

### Análisis del arrastre de errores (2026-12-01; exploratorio, registros de turno de la iteración B1)

- **Arrastre:** tras un SQL_{t−1} incorrecto, 19 de los 30 fallos de B2-min (`20261201-160727`) reutilizan un elemento
  erróneo de SQL_{t−1} que no está en la referencia de t; 11 fallan por otra causa (A0, iteración 0: 20 de 37).
- **Señal de ejecución:** 45 de los 49 SQL_{t−1} incorrectos se ejecutan sin error y devuelven filas; marcar el estado
  por errores de ejecución o resultados vacíos apenas detectaría el arrastre.
- **Señal léxica:** los elementos erróneos reutilizados aparecen en las preguntas como los correctos (tablas 9/9, valores
  7/7, uniones 9/9, columnas 8/17); descartar las columnas sin apoyo eliminaría 9 erróneas y 36 correctas.
- **Conclusión:** son errores plausibles (palabras correctas, estructura equivocada) que ni la instrucción ni una regla
  barata separan. Requieren verificar SQL_{t−1} con su pregunta antes de reutilizarlo (S3, agente con herramientas; S4,
  restricción de la edición) o reformular la pregunta solo con las preguntas del usuario, que siempre son correctas
  (Xiao2022CQRSQL, que advierte que la reformulación también propaga errores; Zhou2026RoseSQL). No se reabre B en S2;
  queda como limitación de las versiones mínimas y como requisito de diseño de S3/S4.

### Línea base C0 (2026-12-01)

- **Ejecución:** `20261201-161649_C-min` con B congelada (huella `af272a65…`); gasto 0,016030 USD (acumulado del ajuste
  0,118818 USD de 0,50 USD).
- **Criterio:** EX en t ≥ 2 de C-min 60,99 % (111/182); G1(b) 97,80 % (178/182). Referencia de las iteraciones de C.
- **Turnos sin todas las tablas:** #1741 t3 y #1748 t3 (`entertainment_awards`) necesitan `festival_detail`, a dos saltos
  de las tablas del estado; #969 t3 y t4 (`company_1`) necesitan `dept_locations`: la base no declara claves foráneas y
  «located» no coincide con «location», de modo que ningún parámetro de C lo resuelve (haría falta lematizar o inferir
  claves por columnas compartidas).

### Congelación de C (2026-12-01; decisión de la autora)

- **Diagnóstico sin modelo** (historial de referencia, muestra de ajuste): con vecinas a distancia 1, recuerdo de tablas
  98,35 % (179/182) y subesquema medio de 3,40 de 5,43 tablas; con distancia 2, 99,45 % (181/182) y 4,29 de 5,43. La
  ganancia posible es de uno o dos turnos (uno de ellos ya acertado sin la tabla), dentro de la variación entre
  ejecuciones, y el subesquema se acercaría al esquema completo, de modo que C apenas se distinguiría de B2-min. K y el
  respaldo no corrigen ninguno de los cuatro turnos incompletos.
- **Decisión:** C se congela en C0 sin iteración C1 (desviación de T036, que preveía C1). `config/estado.toml` queda
  congelado con la huella `af272a65…`. Las bases de SParC son pequeñas (5,43 tablas de media en esta muestra); la
  restricción del esquema debería pesar más en esquemas grandes, lo que se anota para la discusión de la tesis.
- **Arrastre de errores:** no se reabre B en S2; la verificación de SQL_{t−1} antes de reutilizarlo se retoma en la
  implementación completa (S3/S4).

### Revisión de T043 (2026-12-01; antes del registro previo; correcciones aprobadas por la autora)

- **Corregido:**
  1. coincidencia léxica del plural (`movies`/`movie`, `courses`/`course`) con una sola forma normal en
     `normalize_words` y `split_name` (R5); afecta a las tablas `course`, `franchise`, `movie`, `nurse` y `purchase`:
     en el grupo de confirmación, a movie_1, e_learning, college_1 y baseball_1, y en el de ajuste solo a college_3, de
     modo que C0 se midió con la regla anterior en esa base;
  2. la compuerta exige la huella de `config/estado.toml` a todas las ejecuciones con estado (también a las de
     robustez) y la guarda en el informe;
  3. `NOT (…)` conserva la negación por paridad de los `NOT` hasta la cláusula (0 casos en las 9025 consultas de
     referencia);
  4. solo los números canónicos del extractor se muestran sin comillas (`Infinity` o `1e5` son texto);
  5. la descripción del respaldo coincide con el código (R5);
  6. `arnes power` sale con un error claro si el grupo de confirmación no tiene capacidad o el archivo no se lee.
- **Diferido:** las uniones por coma (R2, «Límite conocido»).
- **Comprobación:** G1 en la muestra de ajuste sin cambios (G1(a) 667/667; recuerdo de tablas 179/182) y potencia sin
  cambios (n = 364, diferencia mínima detectable 3,00 pp).

### Ejecución de confirmación (T049; 2026-12-01 y 2026-12-02)

- **Incidencias, sin efecto en las respuestas del modelo:**
  1. A0 (modelo principal) quedó esperando una petición sin respuesta tras el turno 718; se añadió un tiempo máximo de
     60 s por petición (commit `ac49dbd`) y se reanudó la misma ejecución.
  2. El crédito prepagado de la cuenta de Gemini se agotó en el turno 1171 de A0 (error 402); tras la recarga de la
     autora se reanudó la misma ejecución, que terminó con los 1493 turnos.
  3. La primera ejecución de B1-min (`20261202-000415_B1-min_train_s2026`) quedó cancelada al detener el *script*
     durante su estimación previa, con 0 turnos y ninguna llamada al modelo; como no produjo ninguna respuesta, se
     lanzó una ejecución nueva de B1-min, que es la única con resultados.
  4. Un error 503 del proveedor durante el conteo previo de B1-min con el segundo modelo detuvo la ejecución en estado
     `planned`, antes de su primera llamada al modelo; el conteo pasó a reintentarse (commit `694d4c8`) y se reanudó
     la misma ejecución.
  5. Un intento de lanzar ejecuciones en paralelo fue rechazado por el bloqueo del arnés (una ejecución a la vez) sin
     crear ninguna ejecución.
  6. Un corte de red detuvo B2-min con el segundo modelo en el turno 797 (reintentos agotados ante `ConnectError`); se
     reanudó la misma ejecución al volver la conexión.
  7. El límite de gasto mensual del proyecto en Google (error 429) detuvo C-min con el segundo modelo en el turno 574;
     tras subirlo la autora, se reanudó la misma ejecución, que terminó con los 1493 turnos.
- **Gasto real** (`resultados/<ejecución>/resumen.json`): 0,418433 USD con el modelo principal (límite 1,00) y
  1,088794 USD con el segundo modelo (límite 2,00).
- **Decisión tras la compuerta (autora, 2026-12-02):** la ronda de rescate (FR-015) se reserva para un rediseño con
  evidencia previa de un efecto suficiente; con el efecto observado, repetir el mismo diseño superaría G2 solo en torno
  a una de cada cinco veces. Orden: (1) revisar los resultados del segundo modelo; si muestran un efecto claramente
  mayor (≈ +4 pp o más), el rediseño es el mismo conjunto congelado con ese modelo como principal; (2) si no, un agente
  mínimo (A-min, con ejecución y una corrección) con el estado encima, al comienzo de S3, estimado sobre todo el grupo
  de ajuste; (3) el rescate solo se gasta si esa estimación supera claramente +4 pp; si no, S2 se reporta como efecto
  positivo no confirmado y la prueba principal sigue siendo S7.

### Resultado de la compuerta (T050; 2026-12-02)

Informe: `resultados/compuerta/s2_confirmation_s2026_n364_gemini-2.5-flash-lite/` (`informe.json`, `resumen.txt`).

| Criterio                  | Modelo principal (veredicto)                             | Segundo modelo (robustez, sin veredicto)     |
|---------------------------|----------------------------------------------------------|----------------------------------------------|
| G1(a)                     | 100 % · superado                                         | —                                            |
| G1(b)                     | 99,47 % (1116/1122) · superado                           | 99,20 % (1113/1122)                          |
| G2 EX t ≥ 2, C-min − A0   | +2,04 pp [−0,27; +4,31] (63,33 % frente a 61,29 %) · **no superado** | +1,33 pp [−0,35; +3,00] (68,02 % frente a 66,70 %) |
| G3 IM; grupos 2 / 3 / ≥ 4 | +4,95 pp; +1,65 / +1,65 / +2,74 · superado               | +2,47 pp; +1,37 / +2,20 / +0,50              |
| G4 coste por turno        | +3,25 % frente a A0, por debajo de B2-min · superado     | +2,73 % frente a A0, por debajo de B2-min    |
| Procedencia               | 100 % (2986/2986)                                        | 100 % (2986/2986)                            |

- **Veredicto:** la compuerta falla por G2; el resto de criterios se cumple.
- **Paso (1) de la decisión de la autora:** con el segundo modelo, C-min − A0 = +1,33 pp, por debajo de ≈ +4 pp; por
  tanto no procede el rediseño con ese modelo y se sigue el paso (2): A-min con el estado al comienzo de S3, estimado
  sobre el grupo de ajuste, antes de decidir si se gasta el rescate (T051 queda pendiente).
- **Recuento de turnos:** la muestra tiene 1129 turnos con t ≥ 2 (1493 − 364 diálogos), que son los que usan G2 y G3;
  G1(b) comprueba 1122 porque omite los 7 turnos cuyo SQL de referencia no analiza sqlglot. La cifra «1122 con t ≥ 2»
  del registro previo (§4) describe, por tanto, los turnos comprobables de G1(b); el registro previo no se modifica y
  ningún veredicto cambia.
