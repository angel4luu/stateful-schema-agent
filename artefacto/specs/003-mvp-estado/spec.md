# Feature Specification: Prueba de concepto del estado explícito del esquema, con compuerta

**Feature Branch**: `003-mvp-estado` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-12-01

**Status**: Aclarada (sesión del 2026-12-01, 4 preguntas); lista para `speckit-plan`

**Input**: Sprint S2 del Hito 2 (`PLAN_FASES.md`, fase 16; reordenación de los sprints y decisiones de la autora del
2026-12-01). Prueba de concepto, con una sola llamada al modelo por turno, del único mecanismo innovador de la tesis, el
estado explícito del esquema definido en [`001-agente-estado-esquema/spec.md`](../001-agente-estado-esquema/spec.md)
(sección «Definición del estado explícito del esquema»), con una compuerta de continuar o detenerse fijada antes de
construir el agente A.

**Convenciones.** Cada requisito lleva su tipo según el principio II de la constitución (2.1.0) e indica, cuando
procede, el requisito de la especificación 001 del que es análogo («001/FR-0xx»). Las cifras de la RSL que justifican
el estado están en 001 y no se repiten aquí. Los sufijos «-min» designan versiones mínimas, de una sola llamada, de las
configuraciones de 001.

## Contexto y alcance

**Qué aporta este incremento.** Antes de invertir en el agente A (S3) y en B1, B2 y C sobre A (S4), se comprueba, con
el menor coste posible, si el estado explícito del esquema funciona como mecanismo y si aporta exactitud cuando un
modelo lo recibe. Para aislar el estado de todo lo demás, las cuatro configuraciones de este sprint hacen una sola
llamada al modelo por turno, sin herramientas, vinculación, ejemplos ni reintento, y difieren entre sí en un solo paso,
como en la cadena A → B1 → B2 → C de 001.

**Naturaleza de la evidencia.** Es una validación de concepto exploratoria sobre SParC *train* (capítulo IV, §4.3 de la
tesis), no un contraste de H1: no se usa SParC dev, que queda intacto hasta S7, y ningún resultado de este sprint se
presenta como eficacia del componente (principio IV). La compuerta decide si se continúa con el diseño tal como está,
no si la hipótesis se confirma.

**Dentro del alcance:** las configuraciones A0, B1-min, B2-min y C-min; los módulos deterministas de extracción de
elementos, estado, transición y restricción del esquema, reutilizables sin cambios en S4; las muestras de ajuste y de
confirmación de *train*; el protocolo de ajuste, el registro previo y la ejecución de confirmación; la compuerta G1–G4 y
su informe; la ejecución de robustez con un segundo modelo; los dos elementos aplazados de la revisión de T063 que
corresponden a S2; la actualización de la tesis (§4.3) al cerrar el sprint.

**Fuera del alcance** (sprints posteriores): el agente A y sus herramientas, la vinculación paso a paso, la
recuperación por *embeddings*, los ejemplos *few-shot* con cadenas de edición, el reintento ante errores (S3); B1, B2 y
C sobre A y la exposición del estado como herramienta (001/FR-006, S4); R (S5); la elección del modelo base y de k, y
el registro previo de H1, H1c y HR (S6); toda ejecución en SParC dev (S7); cambios en el *prompt* de P (v2), que solo
se modifica con el permiso de la autora.

## Clarifications

### Session 2026-12-01

- Q: ¿Un SQL predicho que se analiza pero falla al ejecutarse actualiza el estado? → A: Sí; todo SQL analizable
  actualiza el estado; el no analizable lo deja igual; ambos casos se registran por separado (FR-008).
- Q: ¿Tamaño de la muestra de confirmación fijo (≈ 200) o calculado? → A: Al menos 200 diálogos; n final fijado en el
  registro previo por *script* desde la discordancia C-min/A0 del ajuste (potencia del 80 % para +3 pp), limitado por
  las bases del grupo de confirmación (FR-014).
- Q: ¿G4 (coste) sigue siendo condición de la compuerta con un coste de C-min ≤ A0? → A: Sí, reformulado: coste por
  turno de C-min ≤ B2-min y ≤ A0 + 10 %; la diferencia con A0 se reporta siempre (SC-009).
- Q: ¿Qué exige G1(a) para superarse? → A: Comprobación de corrección: con el SQL de referencia como historial, el
  100 % de los elementos necesarios aparecidos en los θ turnos anteriores está en el estado; con historial predicho,
  la cobertura y el margen de recuperación solo se reportan (SC-006).

## User Scenarios & Testing *(mandatory)*

Actores: la **investigadora**, que ajusta, registra de antemano, ejecuta y decide, y el **guion del *benchmark***, que
presenta las preguntas de cada diálogo de SParC en orden. No hay usuarios reales (D-A2).

### User Story 1 - Construir el estado y comprobar su mecanismo sin modelo (Priority: P1)

La investigadora obtiene, para cualquier diálogo, el estado del esquema turno a turno a partir de una secuencia de SQL
(predicho o de referencia), con su traza de transiciones y el subesquema restringido que vería C-min, y mide de forma
determinista, sin llamar al modelo, si el estado contiene los elementos que el turno siguiente necesita y si el
subesquema restringido contiene las tablas necesarias.

**Why this priority**: si el mecanismo no conserva los elementos necesarios o la restricción oculta tablas, no tiene
sentido gastar en llamadas al modelo; además, estos módulos son los que S4 reutiliza sin cambios.

**Independent Test**: construir el estado de los diálogos de la muestra de ajuste con el SQL de referencia como
historial y comprobar la cobertura de los elementos heredados, el recuerdo de tablas del subesquema restringido y la
reproducibilidad de las trazas, sin ninguna llamada al modelo.

**Acceptance Scenarios**:

1. **Given** un diálogo y la secuencia de SQL de sus turnos, **When** se construye el estado dos veces, **Then** los
   estados y las trazas son idénticos en cada turno.
2. **Given** un elemento que aparece en SQL_t−2 y no en SQL_t−1, con θ = 2, **When** se construye el estado tras
   SQL_t−1, **Then** el elemento sigue en el estado con edad 1 y su turno de origen.
3. **Given** un SQL_t que no comparte ninguna tabla con el estado, **When** se actualiza el estado, **Then** se retiran
   todos los elementos que no aparecen en SQL_t (reinicio) y la traza lo registra.
4. **Given** el turno 1 de un diálogo, **When** se construye el subesquema de C-min, **Then** es el esquema completo.

---

### User Story 2 - Ajustar las configuraciones en la muestra de ajuste (Priority: P2)

La investigadora ejecuta A0, B1-min, B2-min y C-min sobre la muestra de ajuste y, siguiendo el protocolo (primero B,
luego C, con un número máximo de iteraciones, cada una anotada antes de ejecutarse), fija la representación del estado,
las reglas, θ y los parámetros de la restricción.

**Why this priority**: la compuerta solo es interpretable si las configuraciones se fijan antes de la confirmación y con
datos distintos; el ajuste es la única ocasión de mejorarlas.

**Independent Test**: ejecutar las cuatro configuraciones sobre la muestra de ajuste con un límite de coste y comprobar
que cada iteración figura en el registro de ajuste con su cambio y su resultado esperado anotados antes de su ejecución,
y que la configuración congelada es la mejor según su propio criterio.

**Acceptance Scenarios**:

1. **Given** una iteración de B planificada, **When** se ejecuta, **Then** su entrada en el registro de ajuste (cambio
   y resultado esperado) es anterior a la ejecución, y al terminar se anota el resultado y si se conserva.
2. **Given** tres iteraciones de B ya ejecutadas, **When** se intenta una cuarta, **Then** el protocolo lo impide y B
   queda congelada en la mejor versión.
3. **Given** una iteración que no mejora su criterio, **When** termina, **Then** se descarta y se conserva la versión
   anterior.

---

### User Story 3 - Registro previo, ejecución de confirmación y decisión de la compuerta (Priority: P3)

Con las configuraciones congeladas, la investigadora registra de antemano los criterios G1–G4, el *script* de análisis
y la muestra de confirmación; después ejecuta una sola vez las cuatro configuraciones sobre esa muestra y obtiene un
informe que declara, criterio por criterio, si la compuerta se supera.

**Why this priority**: es el resultado del sprint: decide si se construye A con el diseño actual del estado, si se
aplica la ronda de rescate o si el estado se reporta como exploratorio o negativo.

**Independent Test**: comprobar en el historial del repositorio que los criterios, el *script* y la muestra se fijaron
antes de la ejecución de confirmación, y que el informe de la compuerta se obtiene del registro de esa ejecución sin
llamar al modelo.

**Acceptance Scenarios**:

1. **Given** el registro previo en el repositorio, **When** se lanza la confirmación, **Then** el arnés registra la
   referencia al registro previo y las versiones congeladas de cada configuración.
2. **Given** la ejecución de confirmación terminada, **When** se ejecuta el *script* de análisis, **Then** el informe
   da, para G1–G4, la cifra, el umbral y «superado» o «no superado», y los análisis secundarios marcados como tales.
3. **Given** una compuerta no superada, **When** se decide el rescate, **Then** se aplica un solo rediseño, anotado
   antes de ejecutarse, y una nueva confirmación sobre la muestra de rescate; si vuelve a fallar, no hay tercer intento.

---

### User Story 4 - Robustez con un segundo modelo y cierre del sprint (Priority: P4)

La investigadora ejecuta las cuatro configuraciones congeladas sobre la misma muestra de confirmación con un segundo
modelo de bajo coste, informa sus resultados junto a los del modelo principal y actualiza la tesis (§4.3) con cifras
generadas por *script*.

**Why this priority**: indica si el resultado depende del modelo, sin condicionar la compuerta; el cierre deja la
evidencia en la tesis.

**Independent Test**: comprobar que el informe de robustez usa la misma muestra, las mismas versiones y el mismo
*script*, y que las cifras de §4.3 coinciden con las del informe.

**Acceptance Scenarios**:

1. **Given** la confirmación con el modelo principal terminada, **When** se ejecuta la robustez, **Then** se reportan
   las mismas diferencias que en la compuerta, etiquetadas como robustez y sin decisión asociada.
2. **Given** el sprint cerrado, **When** se compila la tesis, **Then** §4.3 contiene las cifras del informe tomadas por
   macros, sin cifras escritas a mano.

---

### Edge Cases

- **SQL predicho no analizable:** el estado no cambia en ese turno y la incidencia se registra (001, reglas de
  transición); el turno cuenta en las métricas como cualquier otro.
- **SQL predicho que falla al ejecutarse:** actualiza el estado como cualquier SQL analizable y el error se registra
  aparte (FR-008).
- **Turno 1 o estado vacío:** B1-min y B2-min omiten el bloque de estado y su *prompt* coincide con el de A0 (R4);
  C-min recibe el esquema completo.
- **Subesquema restringido sin una tabla necesaria:** el modelo no la ve; el caso se registra y cuenta en G1(b) como
  fallo atribuible a C-min (001/FR-023, objeción N06).
- **Coincidencia léxica sin candidatos:** el subesquema queda formado por el estado y sus vecinos; si queda vacío, se
  aplica el respaldo que se fije en el ajuste de C (FR-012).
- **Cambio de tema:** el reinicio se aplica después del turno, nunca antes (001, Anexo 3, caso 1).
- **Diálogo sin turnos en `train.json`:** se excluye de las muestras (hay 4 en *train*).
- **Ejecución interrumpida a mitad de un diálogo:** al reanudar, el estado interno de la configuración se reconstruye
  desde los turnos registrados sin repetir llamadas (FR-021).
- **Límite de coste alcanzado durante la confirmación:** la ejecución se detiene y se reanuda con un límite mayor; no
  cuenta como segunda ejecución de confirmación mientras no cambie nada congelado.

## Requirements *(mandatory)*

### Functional Requirements

**Configuraciones** (una llamada al modelo por turno; cada una a un paso de la anterior)

- **FR-001** [Diseño de evaluación; análogo mínimo de A] La configuración **A0** MUST usar el *prompt* de P v2 sin
  cambios en su texto, más el SQL predicho del turno anterior como texto; sin herramientas, vinculación, ejemplos ni
  reintento. En el turno 1 equivale a P.
- **FR-002** [Ingeniería: control experimental; análogo de 001/FR-022] La configuración **B1-min** MUST ser A0 más un
  bloque estructurado con los elementos del SQL predicho del turno anterior (tablas, columnas con rol, valores de
  filtro y uniones), recalculado en cada turno, sin memoria; las tablas de ese SQL se presentan primero y marcadas en
  el esquema, igual que el subesquema activo de B2-min (001 marca los elementos arrastrados también en B1; D1).
- **FR-003** [Innovador; análogo de 001/FR-004, FR-005 y FR-008] La configuración **B2-min** MUST ser A0 más el estado
  explícito con memoria: los mismos campos que B1-min más el turno de origen y la edad de cada elemento, actualizados
  con las reglas de transición de 001 (θ = 2 al empezar el ajuste). El subesquema activo MUST presentarse primero y
  marcado en el esquema, como sustituto mínimo de la vinculación de 001/FR-008. B2-min y B1-min MUST diferir solo en la
  memoria (decisión D1): mismos campos y misma representación.
- **FR-004** [Innovador; análogo de 001/FR-023] La configuración **C-min** MUST ser B2-min con el esquema del *prompt*
  restringido a: tablas del estado no retiradas, sus vecinas por clave foránea y las tablas candidatas obtenidas por
  coincidencia léxica determinista de la pregunta con los nombres de tablas y columnas (decisión de la autora,
  2026-12-01; los *embeddings* llegan en S4). Con el estado vacío (turno 1), C-min MUST recibir el esquema completo.
- **FR-005** [Diseño de evaluación; principio IV] Las cuatro configuraciones MUST compartir modelo, versión,
  decodificación, muestra, esquema de partida y métricas; las únicas diferencias admitidas son las de FR-001 a FR-004.

**Estado y restricción** (módulos deterministas)

- **FR-006** [Innovador (reglas) + Ingeniería (analizador); análogo de 001/FR-005] El estado MUST derivarse solo del
  SQL predicho por la configuración, nunca del SQL de referencia, con reglas sin LLM; la misma entrada MUST producir el
  mismo estado y la misma traza. Cada transición MUST registrarse (añadidos, conservados, envejecidos, retirados,
  reinicio, con el SQL que la causa).
- **FR-007** [Ingeniería] El analizador que extrae los elementos de un SQL MUST procesar al menos el 99 % de los SQL de
  referencia de SParC *train* (análogo de 001/SC-011) y MUST asignar a cada columna sus roles (selección, filtro,
  agrupación, orden). El analizador se fijó en el plan midiendo los candidatos sobre *train* (`sqlglot`, R1 de research.md).
- **FR-008** [Diseño de evaluación] Todo SQL predicho que el analizador procesa MUST actualizar el estado, aunque falle
  al ejecutarse: el estado se define por el SQL que el sistema produjo, que el modelo ve también como texto en el turno
  siguiente, y la ejecución no añade ni quita elementos. El SQL no analizable deja el estado sin cambios. Ambos casos
  (no analizable y error de ejecución) MUST contarse y registrarse por separado.
- **FR-009** [Ingeniería; reutilización en S4] Los módulos de extracción, estado, transición, representación y
  restricción MUST ser independientes de la configuración que los usa, con entradas y salidas declaradas, de modo que
  S4 los reutilice sin cambios y pueda exponerlos como herramientas (001/FR-006, aplazado a S4).

**Muestras** (solo SParC *train*)

- **FR-010** [Diseño de evaluación] Las bases de *train* MUST repartirse, con una semilla registrada, en tres grupos
  disjuntos: ajuste, confirmación y rescate. La **muestra de ajuste** MUST tener unos 60 diálogos, con peso hacia los de
  4 o más turnos; la **muestra de confirmación**, unos 200 diálogos, con preferencia por los de 4 o más turnos, y sus
  bases MUST ser disjuntas de las de ajuste; la **muestra de rescate** MUST tomarse solo de bases no usadas por las otras
  dos. El tamaño final de la muestra de confirmación se fija en el registro previo (FR-014); el grupo de confirmación
MUST contener bases suficientes para unos 400 diálogos sin reducir el de rescate por debajo de unos 200. Las muestras
MUST guardarse con su semilla, sus criterios y la huella de `train.json`.
- **FR-011** [Diseño de evaluación] Antes de cada ejecución con modelo real MUST obtenerse la estimación de coste del
  arnés; la autora fija el límite en USD de cada ejecución.

**Protocolo de ajuste**

- **FR-012** [Diseño de evaluación; principio III] El ajuste MUST hacerse solo sobre la muestra de ajuste y en este
  orden: primero B (representación del estado, reglas de transición, θ ∈ {1, 2, 3}, campos y una línea de instrucción),
  con un máximo de 3 iteraciones, y se congela; después C (profundidad de vecinos, número de candidatos y respaldo), con
  un máximo de 2 iteraciones. Los cambios de representación o de instrucción se aplican a la vez a B1-min y B2-min para
  conservar D1.
- **FR-013** [Diseño de evaluación] Cada iteración MUST anotarse en `research.md` antes de ejecutarse (cambio y resultado
  esperado) y conservarse solo si mejora su propio criterio: para B, la EX de B2-min en los turnos t ≥ 2; para C, la EX
  de C-min en los turnos t ≥ 2 sin bajar el recuerdo de tablas de G1(b) del 95 %. Con empate se conserva la versión
  anterior. Al congelar B, C-min se ejecuta de nuevo con B congelada (línea base C0), y las iteraciones de C se comparan
  con C0. El arnés MUST impedir una cuarta iteración de B, una tercera de C y la ejecución de una iteración que no conste
  en un commit anterior. El *prompt* base de A0, el modelo, la decodificación, las muestras y las métricas MUST permanecer fijos
  durante todo el ajuste.

**Registro previo y confirmación**

- **FR-014** [Diseño de evaluación; principio III] Antes de la ejecución de confirmación MUST quedar en el repositorio,
  en un commit propio: los criterios G1–G4 con sus umbrales, el *script* de análisis, la muestra de confirmación, las
  versiones congeladas de las configuraciones y el tamaño n de la muestra de confirmación. n MUST ser de al menos 200
  diálogos y lo fija un *script* a partir de la discordancia por turno entre C-min y A0 observada en el ajuste, para una
  potencia del 80 % ante una diferencia de +3 pp en G2; n MUST limitarse a lo que permiten las bases del grupo de
  confirmación, sin tomar bases del grupo de rescate. El cálculo y la diferencia mínima detectable con ese n se
  registran en el registro previo; la regla de decisión de G1–G4 no cambia.
- **FR-015** [Diseño de evaluación] La confirmación MUST ser una sola ejecución de las cuatro configuraciones. Si la
  compuerta no se supera, MUST admitirse una sola ronda de rescate: un rediseño anotado antes de ejecutarse y una nueva
  confirmación sobre la muestra de rescate con los mismos criterios. Si falla de nuevo, el estado MUST reportarse como
  exploratorio o negativo y la propuesta se reencuadra; no hay tercer intento.
- **FR-016** [Diseño de evaluación] Las cuatro configuraciones congeladas MUST ejecutarse también sobre la muestra de
  confirmación con un segundo modelo de bajo coste, elegido por la autora antes de la confirmación; sus resultados se
  reportan como robustez y no forman parte de la compuerta.

**Análisis e informe**

- **FR-017** [Diseño de evaluación] El *script* de análisis MUST calcular, desde los registros y sin llamar al modelo,
  G1–G4 y los análisis secundarios (SC-010), con intervalos al 95 % por *bootstrap* pareado por diálogo con semilla
  fija, y escribir un resumen versionado del que la tesis toma las cifras.
- **FR-018** [Diseño de evaluación; principio III] Todas las ejecuciones MUST usar historial predicho, reportar QM, IM
  y EX agregadas y por grupo de turno, y registrar *tokens*, coste, modelo, versión, fecha, decodificación y semilla,
  como en S1.
- **FR-019** [Diseño de evaluación; principio IV] Los resultados MUST presentarse como validación de concepto en
  *train*: ninguna conclusión de eficacia del estado y ningún uso de SParC dev.

**Ingeniería del arnés** (aplazados de la revisión de T063 que corresponden a S2)

- **FR-020** [Ingeniería] El catálogo de configuraciones de la interfaz local MUST tomarse del registro de
  configuraciones, de modo que A0, B1-min, B2-min y C-min aparezcan sin editar la interfaz.
- **FR-021** [Ingeniería] Reanudar una ejecución a mitad de un diálogo MUST reconstruir el estado interno de la
  configuración (B1-min, B2-min y C-min) a partir de los turnos registrados, sin repetir llamadas al modelo, y el
  estado reconstruido MUST ser idéntico al que se habría obtenido sin interrupción.
- **FR-022** [Ingeniería] Cada turno de B1-min, B2-min y C-min MUST registrar el bloque de estado que recibió el modelo,
  la traza de la transición y, en C-min, el subesquema restringido, para que G1 y la revisión turno a turno no requieran
  volver a ejecutar.

**Cierre**

- **FR-023** [Diseño de evaluación; principio V] Al cerrar el sprint, el capítulo IV, §4.3 de la tesis («Validación de
  concepto del estado del esquema») MUST describir las configuraciones, las muestras, el protocolo, el registro previo y
  el resultado de la compuerta, con todas las cifras tomadas por macros de un *script*; `PLAN_FASES.md` y `README.md`
  MUST actualizarse en el mismo commit.

### Key Entities *(include if feature involves data)*

- **Elementos de un SQL**: tablas, columnas con sus roles, valores de filtro (columna, operador, valor) y uniones
  (clave foránea, clave primaria) extraídos de un SQL.
- **Estado del esquema**: los elementos activos del diálogo con turno de origen y edad, versionado por turno (001).
- **Traza de transición**: por turno, los elementos añadidos, conservados, envejecidos y retirados, el reinicio si lo
  hay y el SQL que la causa.
- **Subesquema restringido**: las tablas (con sus columnas y claves) que recibe C-min en un turno, con el origen de cada
  tabla (estado, vecina, candidata o respaldo).
- **Muestra**: los diálogos de un grupo (ajuste, confirmación, rescate), con semilla, criterios, bases y huella.
- **Iteración de ajuste**: cambio, resultado esperado (anotados antes), resultado obtenido y decisión de conservarla.
- **Registro previo**: criterios, umbrales, *script*, muestra y versiones congeladas, con su commit.
- **Informe de la compuerta**: cifras, intervalos y veredicto de G1–G4, análisis secundarios y robustez.

## Success Criteria *(mandatory)*

### Measurable Outcomes

**Criterios de proceso** (deben cumplirse o, si fallan, declararse)

- **SC-001**: El 100 % de las transiciones es reproducible: repetir la construcción del estado con la misma secuencia
  de SQL produce el mismo estado y la misma traza (análogo de 001/SC-004).
- **SC-002**: El analizador procesa al menos el 99 % de los SQL de referencia de *train* (FR-007).
- **SC-003**: El 100 % de los turnos usa historial predicho y ningún estado procede del SQL de referencia, verificable
  en el registro.
- **SC-004**: Cada iteración de ajuste y el registro previo constan en el repositorio antes de la ejecución que
  gobiernan, verificable por el historial de commits; hay como máximo 3 iteraciones de B, 2 de C y una ronda de rescate.
- **SC-005**: Ninguna ejecución con modelo real supera el límite en USD fijado por la autora.

**Compuerta** (en la muestra de confirmación; todos deben superarse)

- **SC-006 (G1, mecanismo, sin modelo)**: (a) comprobación de corrección: con el SQL de referencia como historial
  (solo fuera de línea), el estado contiene el 100 % de los elementos necesarios en t ≥ 2 que aparecieron en los θ
  turnos anteriores; con el historial predicho de cada
  configuración se reporta la cobertura y el margen de recuperación (turnos en que SQL_t−1 predicho omitió un elemento
  que el turno t necesita y el estado aún lo conserva); (b) el subesquema restringido de C-min contiene todas las
  tablas necesarias según el SQL de referencia en al menos el 95 % de los turnos t ≥ 2.
- **SC-007 (G2, efecto principal, análogo de H1)**: la EX de C-min menos la de A0 en los turnos t ≥ 2 es de al menos
  +3 pp y su intervalo al 95 % por *bootstrap* pareado por diálogo excluye el 0.
- **SC-008 (G3, sin perjuicio frente a A0)**: la IM de C-min no es inferior a la de A0 en más de 1 pp, y en ningún
  grupo de turno (2, 3, ≥ 4) la EX de C-min es inferior a la de A0 en más de 3 pp.
- **SC-009 (G4, coste)**: el coste medio por turno de C-min es menor o igual que el de B2-min (la restricción no
  encarece el *prompt*) y no supera en más de un 10 % el de A0; la diferencia frente a A0 se reporta siempre. Motivo:
  los esquemas de SParC son pequeños (mediana de 66 *tokens* por turno, 001) y el bloque del estado tiene un coste
  propio que no depende de la restricción.

**Análisis secundarios** (se reportan; no son condiciones de la compuerta)

- **SC-010**: Se reportan, con su intervalo, B2-min − A0; C-min − B2-min (análogo de H1c); y B2-min − B1-min (memoria,
  exploratorio por la decisión F2, leído junto al margen de recuperación de G1); QM e IM junto a EX en todas las
  diferencias.
- **SC-011**: Se reportan los resultados de robustez con el segundo modelo (FR-016) y el coste total gastado en el
  sprint.
- **SC-012**: Las cifras de §4.3 coinciden con las del informe de la compuerta y proceden de macros (FR-023).

## Assumptions

- El arnés, la configuración P v2, el modelo `gemini-2.5-flash-lite`, la decodificación, las métricas oficiales y la
  interfaz de S1 se reutilizan sin cambios en su comportamiento; las configuraciones nuevas se añaden al registro de
  configuraciones sin tocar la conducción del diálogo.
- «Elementos necesarios» de un turno son los del SQL de referencia de ese turno; se usan solo fuera de línea (G1 y el
  informe), nunca en la inferencia.
- SParC *train* tiene 3034 diálogos en 140 bases; 682 diálogos tienen 4 o más turnos y se reparten en 107 bases, lo que
  permite tres grupos disjuntos de bases (comprobado con `train.json` el 2026-12-01; las cifras definitivas las escribe
  el *script* de muestras).
- El grupo de turno «≥ 4» une los grupos oficiales 4 y > 4, que por separado tienen pocos turnos en *train*.
- El coste por turno se calcula con los *tokens* que devuelve el proveedor y los precios de `config/precios.toml`.
- El segundo modelo y su precio se fijan antes de la confirmación; si es de otro proveedor, se añade su cliente sin
  cambiar las configuraciones.
- Las bases usadas en S2 se registran para que el piloto de S6, también en *train*, declare el solapamiento si lo hay.
- La interfaz no necesita pantallas nuevas: muestra las nuevas configuraciones con las pantallas de S1; el bloque de
  estado y el subesquema de cada turno se guardan en el registro (FR-022) y se muestran bajo cada turno en la pantalla
  de diálogo.

## Trazabilidad con la especificación 001

| Este sprint | 001 | Relación |
|---|---|---|
| A0 (FR-001) | A (FR-001, FR-003) | Mínimo: SQL_t−1 como texto, sin vinculación, herramientas ni reintento |
| B1-min (FR-002) | B1 (FR-022) | Mismo bloque de elementos de SQL_t−1, sin vinculador |
| B2-min (FR-003) | B2 (FR-004, FR-005, FR-008) | Mismo estado y reglas; subesquema activo marcado en lugar de vinculación |
| C-min (FR-004) | C (FR-023) | Candidatos léxicos en lugar de *embeddings*; sin elementos vinculados |
| FR-006, FR-007, SC-001, SC-002 | FR-005, SC-004, SC-011 | Mismas reglas, reproducibilidad y cobertura del analizador |
| FR-009 | FR-006 | Módulos listos para exponerse como herramientas en S4 |
| G1(b) (SC-006) | FR-023 (recuerdo del subesquema, objeción N06) | Medido con el historial predicho, sin la referencia en la inferencia |
| G2 (SC-007) | H1 (SC-005) | Análogo en *train*, con EX en t ≥ 2; no contrasta H1 |
| SC-010 | H1c, H1b (SC-005b, SC-005c) | Análogos exploratorios |
| SC-009 | H3 (SC-007) | Coste por turno de C frente a A |
