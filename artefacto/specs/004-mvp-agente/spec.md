# Feature Specification: MVP-agente: el estado explícito del esquema dentro de un agente mínimo (diseño 2 × 2)

**Feature Branch**: `004-mvp-agente` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-12-02

**Status**: Aprobada por la autora (2026-12-02), con los valores por defecto confirmados; lista para `speckit-plan`

**Input**: Inicio del sprint S3 del Hito 2, por decisión de la autora del 2026-12-02 tras la compuerta de S2
(`specs/003-mvp-estado/research.md`, «Decisión tras la compuerta» y «Resultado de la compuerta»): la compuerta falló
por G2 (C-min − A0 = +2,04 pp, IC 95 % de −0,27 a +4,31; segundo modelo +1,33 pp) y, según el paso (2) de esa decisión,
se construye un agente mínimo (A-min) con el estado encima, se estima en el grupo de ajuste y solo se gasta el rescate
si el efecto del estado dentro del agente supera claramente +4 pp.

**Convenciones.** Cada requisito lleva su tipo según el principio II de la constitución (2.1.0) e indica, cuando
procede, el requisito de 001 o de 003 del que es análogo («001/FR-0xx», «003/FR-0xx»). Las cifras de S2 citadas
proceden de `resultados/compuerta/s2_confirmation_s2026_n364_gemini-2.5-flash-lite/informe.json` y del análisis de
errores anotado en `specs/003-mvp-estado/research.md`; las de la RSL están en 001 y no se repiten aquí.

## Contexto y alcance

**Qué aporta este incremento.** S2 mostró que el estado funciona como mecanismo (G1, procedencia) y que su efecto en
una sola llamada es positivo pero no confirmado. El análisis de errores de S2 (exploratorio) sugiere por qué: el estado
mejora la EX tras un turno anterior correcto y la empeora tras uno erróneo, porque arrastra el SQL equivocado. Un agente
que ejecuta su SQL y lo corrige ante un error o un resultado vacío produce menos turnos erróneos, de modo que el estado
recibe más a menudo una entrada correcta. Este sprint construye ese agente mínimo y mide, en un diseño 2 × 2 con el mismo
modelo y la misma muestra, tres efectos:

| Efecto                          | Contraste                              | Pregunta                                                      |
|---------------------------------|----------------------------------------|---------------------------------------------------------------|
| Flujo agéntico                  | A-min − A0                             | ¿Ejecutar y corregir mejora la llamada única?                 |
| Estado dentro del agente        | (A-min + estado) − A-min               | ¿El estado aporta cuando el agente corrige sus errores?       |
| Interacción                     | [(A-min + estado) − A-min] − (C-min − A0) | ¿El agente amplifica el efecto del estado?                  |

**Naturaleza de la evidencia.** La estimación en el grupo de ajuste es exploratoria y no tiene veredicto. Solo la
confirmación sobre el grupo de rescate, si se activa, tiene registro previo y compuerta; esa confirmación es la única
ronda de rescate de 003/FR-015 (tarea T051 de 003), de modo que, si falla, el estado se reporta como exploratorio o
negativo y no hay tercer intento. Ningún resultado se presenta como eficacia del agente completo de 001 (principio IV):
A-min mide solo el bucle de ejecución y una corrección. SParC *dev* no se usa (queda para S7).

**Dentro del alcance:** las configuraciones nuevas A-min y A-min + estado; la reutilización sin cambios de A0 y C-min
congeladas en 003; la instrucción de corrección; la estimación 2 × 2 en el grupo de ajuste con su informe; la regla para
decidir el rescate; si se activa, el registro previo, la confirmación y el informe de la compuerta sobre el grupo de
rescate; la actualización de la tesis (capítulo IV) al cerrar el sprint.

**Fuera del alcance** (sprints posteriores): las herramientas de exploración del esquema y de búsqueda de valores, la
vinculación paso a paso, el historial acotado a k preguntas, los ejemplos *few-shot* con cadenas de edición y la decisión
del modelo sobre qué herramienta llamar (agente A completo, resto de S3); B1, B2 y C sobre A (S4); R (S5); la ejecución
con un segundo modelo (salvo decisión expresa de la autora); toda ejecución en SParC *dev*; cambios en los *prompts*, la
configuración del estado o las muestras congelados en 003.

## Clarifications

### Session 2026-12-02

- Q: ¿Regla para activar el rescate? → A: Efecto del estado dentro del agente ≥ +4,0 pp en EX t ≥ 2 y límite inferior
  del intervalo al 95 % > 0 (FR-013), valor por defecto confirmado por la autora.
- Q: ¿La corrección se dispara también ante un resultado vacío? → A: Sí, además de error y tiempo agotado; las
  correcciones de correcto a incorrecto se reportan (FR-002, FR-012).
- Q: ¿Se ejecuta un segundo modelo en este sprint? → A: No, salvo decisión expresa posterior de la autora.
- Q: ¿Qué recibe la llamada de corrección? (planteada en `speckit-plan`) → A: La entrada completa de la generación más
  un bloque de corrección, para conservar el historial y, en A-min + estado, el estado (FR-005; research.md R2).
- Q: ¿Se usa un marco de agentes (p. ej., LangGraph)? (planteada en `speckit-plan`) → A: Sí: el flujo de A-min se
  implementa como un grafo de LangGraph cuyos nodos usan el cliente y el arnés propios, sin cambiar el flujo fijo de
  FR-002 (decisión de la autora; research.md R12).

## User Scenarios & Testing *(mandatory)*

La actora es la autora de la tesis, que necesita evidencia controlada sobre el estado dentro de un agente y sobre el
aporte del flujo agéntico, con el menor gasto posible y sin comprometer la ronda de rescate antes de tiempo.

### User Story 1 - Construir A-min y A-min + estado y comprobarlos sin modelo (Priority: P1)

La autora necesita las dos configuraciones agénticas mínimas funcionando de extremo a extremo en el arnés, con un
modelo simulado, para verificar el bucle de corrección, la actualización del estado con el SQL final del turno y el
registro de cada paso antes de gastar en llamadas reales.

**Why this priority**: Sin las configuraciones no hay ninguna medida; y comprobar el bucle sin modelo evita gastar en
ejecuciones con errores de lógica.

**Independent Test**: Ejecutar A-min y A-min + estado con el modelo simulado sobre una muestra pequeña y comprobar en
los registros que la corrección se dispara solo ante error o resultado vacío, como máximo una vez por turno, que el SQL
final sigue la regla de elección y que el estado registrado coincide con el reconstruido desde los SQL finales.

**Acceptance Scenarios**:

1. **Given** un turno cuyo primer SQL se ejecuta sin error y devuelve filas, **When** lo procesa A-min, **Then** no hay
   corrección, se hace una sola llamada y el SQL final es el primero.
2. **Given** un turno cuyo primer SQL falla al ejecutarse, **When** lo procesa A-min, **Then** se hace una única llamada
   de corrección con el SQL y el mensaje de error, y el SQL final se elige según la regla de FR-004.
3. **Given** un turno de A-min + estado con corrección, **When** termina, **Then** el estado se actualiza una sola vez,
   con el SQL final, y el turno siguiente recibe ese SQL como historial.
4. **Given** las mismas entradas y respuestas simuladas, **When** se repite la ejecución, **Then** los SQL finales, los
   estados y los registros son idénticos.

---

### User Story 2 - Estimar el diseño 2 × 2 en el grupo de ajuste y decidir el rescate (Priority: P2)

La autora necesita una estimación de los tres efectos con el modelo principal, sobre todos los diálogos del grupo de
ajuste, para decidir con datos si se gasta la única ronda de rescate.

**Why this priority**: Es el objetivo del sprint según la decisión de la autora; sin ella no puede decidirse el rescate.

**Independent Test**: Con las cuatro ejecuciones completas sobre la muestra del grupo de ajuste, el informe de
estimación se genera desde los registros sin llamar al modelo y aplica la regla de FR-013 de forma reproducible.

**Acceptance Scenarios**:

1. **Given** las cuatro ejecuciones completas sobre la misma muestra, **When** se genera el informe, **Then** contiene
   los tres efectos con su intervalo al 95 %, las métricas por grupo de turno, la tasa de corrección, el coste por turno
   y el desglose tras turno anterior correcto o erróneo.
2. **Given** el informe, **When** se aplica la regla de rescate, **Then** el resultado («activar rescate» o «no
   activar») sale del *script*, no de una lectura manual, y se anota en `research.md` con la decisión de la autora.
3. **Given** que la regla no activa el rescate, **When** se cierra el sprint, **Then** el estado se reporta como efecto
   positivo no confirmado en una sola llamada, junto con la estimación del agente, y la prueba principal sigue siendo S7.

---

### User Story 3 - Registro previo y confirmación sobre el grupo de rescate (Priority: P3, condicional)

Si la regla de FR-013 activa el rescate, la autora necesita un registro previo y una confirmación sobre el grupo de
rescate que contraste el efecto del estado dentro del agente y, como hipótesis secundaria, el del flujo agéntico.

**Why this priority**: Depende del resultado de US2; si no se activa, no se ejecuta.

**Independent Test**: El registro previo queda en un commit propio antes de cualquier ejecución sobre el grupo de
rescate; el informe de la compuerta se genera desde los registros y nombra los criterios que fallan.

**Acceptance Scenarios**:

1. **Given** el rescate activado, **When** se prepara la confirmación, **Then** el registro previo fija los criterios,
   n, la muestra de rescate, las versiones congeladas y los límites de gasto, en un commit anterior a la primera
   ejecución.
2. **Given** las cuatro ejecuciones de confirmación, **When** se genera el informe, **Then** da el veredicto de la
   compuerta del estado dentro del agente y el contraste del flujo agéntico, cada uno con su intervalo.
3. **Given** una compuerta no superada, **When** se cierra el sprint, **Then** el estado se reporta como exploratorio o
   negativo y no hay otra ronda (003/FR-015).

---

### User Story 4 - Cierre del sprint y documentos vivos (Priority: P4)

La autora necesita que la tesis, el README y `PLAN_FASES.md` reflejen el sprint con cifras generadas por *script*.

**Why this priority**: Cierra el sprint según las reglas del repositorio; no aporta evidencia nueva.

**Independent Test**: La sección del capítulo IV compila con macros generadas por *script* y sin cifras escritas a
mano; el README describe cómo reproducir la estimación.

**Acceptance Scenarios**:

1. **Given** el informe de estimación (y, si procede, el de la compuerta), **When** se genera el archivo de macros,
   **Then** la sección del capítulo IV usa solo esas macros.
2. **Given** el sprint cerrado, **When** se revisan los documentos vivos, **Then** los tres reflejan el resultado y la
   decisión sobre el rescate.

---

### Edge Cases

- **Resultado vacío legítimo:** una consulta correcta puede devolver cero filas; la corrección se dispara igual, pero si
  el modelo devuelve el mismo SQL, el turno queda sin cambios (FR-004) y se cuenta como «corrección sin cambio».
- **La corrección empeora:** un primer SQL que devolvía un conjunto vacío y una corrección que falla al ejecutarse; se
  conserva el primero (FR-004).
- **Respuesta de corrección vacía o no analizable:** se conserva el primer SQL; el caso se registra.
- **Error del proveedor durante la corrección:** se reintenta como cualquier llamada (reintentos del cliente); si se
  agotan, la ejecución se detiene; al reanudar, el turno incompleto se repite entero (el arnés reanuda por turno) y
  el coste de la llamada descartada queda registrado como gasto de turnos incompletos.
- **Límite de gasto en un turno con corrección:** antes de la primera llamada del turno se comprueba que el límite
  cubre la generación y una corrección; si no, la ejecución se detiene antes de empezar el turno, sin llamadas
  descartadas.
- **Turno 1:** A-min + estado se comporta como A-min con el esquema completo (estado vacío, como C-min en 003/FR-004).
- **Tiempo de ejecución agotado** (consulta lenta): cuenta como error de ejecución y dispara la corrección.

## Requirements *(mandatory)*

### Functional Requirements

**Configuraciones**

- **FR-001** [Diseño de evaluación; principio IV] Las configuraciones A0 y C-min MUST reutilizarse exactamente como se
  congelaron en 003 (mismos *prompts*, parámetros del estado, restricción del esquema y versiones), sin cambios en su
  código ni en su configuración.
- **FR-002** [Diseño de evaluación; análogo mínimo de 001/A] La configuración **A-min** MUST ser A0 más un bucle fijo
  de ejecución y corrección: (1) genera el SQL con el *prompt* de A0; (2) lo ejecuta; (3) si la ejecución falla, agota
  el tiempo o devuelve cero filas, hace como máximo **una** llamada de corrección; (4) elige el SQL final (FR-004). No
  tiene herramientas de exploración, vinculación, ejemplos ni historial acotado; el orden de los pasos es fijo
  (decisión D-A3 con autonomía acotada: el modelo solo decide cómo corregir).
- **FR-003** [Innovador (estado, de 003) + Diseño de evaluación (bucle)] La configuración **A-min + estado** MUST ser
  C-min más el mismo bucle de FR-002: genera con el *prompt*, el estado y el subesquema de C-min, y la corrección recibe
  el mismo esquema restringido que la generación. A-min y A-min + estado MUST diferir solo en lo que difieren A0 y
  C-min.
- **FR-004** [Diseño de evaluación] Regla del SQL final: si no hay corrección, el primer SQL; si la hay, el SQL
  corregido salvo que esté vacío, no se pueda analizar o falle al ejecutarse, en cuyo caso se conserva el primero. Si
  el SQL corregido es idéntico al primero, el turno se registra como «corrección sin cambio».
- **FR-005** [Diseño de evaluación] La instrucción de corrección MUST ser una sola, compartida por A-min y A-min +
  estado, y consistir en la misma entrada que recibió la generación del turno (pregunta, historial, esquema y, en A-min
  + estado, el bloque de estado) seguida de un bloque fijo con el SQL del primer intento y el mensaje de error, de
  tiempo agotado o el aviso de resultado vacío. MUST fijarse antes de la estimación de US2, sin iteraciones de ajuste con
  métricas: solo se admite una prueba de humo con el modelo simulado y otra con el modelo real; la del modelo real, sobre a lo sumo 5
  diálogos fuera del grupo de ajuste para detectar errores de formato, sin leer métricas.
- **FR-006** [Diseño de evaluación; principio IV] Las cuatro configuraciones del diseño 2 × 2 MUST compartir modelo,
  versión, decodificación, muestra, esquema de partida, evaluación y límites de ejecución; las únicas diferencias
  admitidas son las de FR-002 y FR-003.

**Estado e historial**

- **FR-007** [Diseño de evaluación; análogo de 003/FR-008] En A-min + estado, el estado MUST actualizarse una sola vez
  por turno, con el SQL final, siguiendo las reglas de 003/FR-008 (todo SQL analizable actualiza el estado; el no
  analizable lo deja igual). El historial del turno siguiente MUST ser el SQL final en las dos configuraciones
  agénticas. El primer SQL descartado no entra en el estado ni en el historial, pero se registra.
- **FR-008** [Diseño de evaluación; análogo de 003/SC-003] La procedencia MUST comprobarse en el 100 % de los turnos de
  A-min + estado: el estado registrado coincide con el reconstruido desde los SQL finales.

**Registro y coste**

- **FR-009** [Diseño de evaluación; principio III] Cada turno de las configuraciones agénticas MUST registrar: el primer
  SQL y su resultado de ejecución, si hubo corrección y por qué (error, tiempo agotado o resultado vacío), el SQL
  corregido y su ejecución, el SQL final, y los *tokens*, la latencia y el coste de cada llamada.
- **FR-010** [Diseño de evaluación] Antes de cada ejecución con modelo real MUST obtenerse la estimación de coste del
  arnés, que debe contemplar la llamada de corrección como cota superior; la autora fija el límite en USD de cada
  ejecución (003/FR-011).

**Estimación en el grupo de ajuste (US2)**

- **FR-011** [Diseño de evaluación] La muestra de estimación MUST ser la de todos los diálogos utilizables del grupo de
  ajuste de 003 (bases de ajuste, con al menos 3 turnos), fijada con semilla y huella; incluye los 60 diálogos de la
  muestra de ajuste de S2, lo que se declara como limitación. No MUST tomar diálogos de los grupos de confirmación ni de
  rescate.
- **FR-012** [Diseño de evaluación] Las cuatro configuraciones MUST ejecutarse una vez sobre esa muestra con el modelo
  principal de 003 (`gemini-2.5-flash-lite`). El informe MUST calcularse desde los registros, sin llamar al modelo:
  EX en t ≥ 2, IM, QM, EX por grupo de turno (2, 3, ≥ 4) por configuración; los tres efectos de la tabla de contexto,
  más el efecto de referencia del estado en una llamada (C-min − A0, necesario para la interacción), con intervalos al 95 % por *bootstrap* pareado por diálogo (10 000 remuestras, semilla 2026, como en 003); la tasa de
  corrección, la proporción de correcciones que cambian el SQL y las que pasan de incorrecto a correcto y de correcto a
  incorrecto; la EX tras turno anterior correcto y tras turno anterior erróneo por configuración; el coste medio por
  turno y la G1(b) del subesquema de A-min + estado.
- **FR-013** [Diseño de evaluación; decisión de la autora 2026-12-02] La regla para activar el rescate MUST aplicarse
  por *script* sobre el informe: se activa solo si el efecto del estado dentro del agente es de al menos +4,0 pp en EX
  t ≥ 2 y el límite inferior de su intervalo al 95 % es mayor que 0. La decisión final y su anotación en `research.md`
  corresponden a la autora; la regla no se modifica tras ver los resultados.

**Confirmación sobre el grupo de rescate (US3, condicional)**

- **FR-014** [Diseño de evaluación; 003/FR-014 y FR-015] Si se activa el rescate, antes de cualquier ejecución sobre el
  grupo de rescate MUST quedar en un commit propio un registro previo con: la muestra de rescate (mismo n que la
  confirmación de S2, n = 364, si la capacidad del grupo lo permite), las cuatro configuraciones congeladas (incluida la
  instrucción de corrección), los criterios y umbrales, el *script* de análisis y los límites de gasto.
- **FR-015** [Diseño de evaluación] La compuerta del rescate MUST contrastar el estado dentro del agente con los
  criterios de 003 adaptados: G1(b) ≥ 95 % para A-min + estado; G2′ = (A-min + estado) − A-min en EX t ≥ 2 de al menos
  +3 pp con intervalo al 95 % que excluya el 0; G3′ sin perjuicio (IM ≥ −1 pp y cada grupo de turno ≥ −3 pp frente a
  A-min); G4′ coste por turno de A-min + estado ≤ 1,10 × A-min; procedencia al 100 %. El efecto del flujo agéntico
  (A-min − A0) MUST contrastarse como hipótesis secundaria registrada (diferencia positiva con intervalo que excluya el 0), sin formar
  parte de la compuerta; la interacción se reporta con su intervalo, sin veredicto.
- **FR-016** [Diseño de evaluación] La confirmación MUST ser una sola ejecución de cada configuración; reanudar tras una
  parada técnica no cuenta como otra. Si la compuerta falla, el estado se reporta como exploratorio o negativo (003/FR-015).

**Código y cierre**

- **FR-017** [Ingeniería; R14 de 003] El bucle de ejecución y corrección MUST implementarse una sola vez, reutilizable
  por las dos configuraciones agénticas, con el núcleo inmutable, estrategias por configuración e inyección por
  constructor de 003; los módulos de estado de 003 MUST reutilizarse sin cambios.
- **FR-018** [Ingeniería] Todo análisis MUST poder recalcularse desde los registros sin llamar al modelo, y las
  ejecuciones MUST poder reanudarse sin repetir turnos ya registrados (arnés de 002); un turno incompleto se repite
  entero y el coste de sus llamadas descartadas MUST registrarse.
- **FR-019** [Diseño de evaluación; documentos vivos] Al cerrar el sprint, la tesis (capítulo IV, sección del
  MVP-agente) MUST actualizarse con macros generadas por *script* desde los informes; el README y `PLAN_FASES.md`
  MUST reflejar el resultado y la decisión sobre el rescate.

### Key Entities

- **Configuración agéntica:** A-min o A-min + estado; compone una configuración de una llamada de 003 (A0 o C-min) con
  el bucle de ejecución y corrección.
- **Paso de corrección:** motivo (error, tiempo agotado, resultado vacío), SQL de entrada, mensaje, SQL corregido, su
  ejecución y si cambió el SQL final.
- **Registro de turno agéntico:** extiende el registro de turno del arnés con el primer SQL, el paso de corrección y el
  SQL final.
- **Informe de estimación 2 × 2:** métricas por configuración, tres efectos con intervalo, estadísticas de corrección,
  desglose por turno anterior y resultado de la regla de rescate.
- **Registro previo del rescate e informe de la compuerta:** como en 003, con los criterios G′ de FR-015.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** Con el modelo simulado, el 100 % de los turnos cumple la regla de disparo (como máximo una corrección,
  solo ante error, tiempo agotado o resultado vacío) y la regla del SQL final de FR-004.
- **SC-002** La procedencia del estado de A-min + estado es del 100 % en todas las ejecuciones (FR-008).
- **SC-003** Repetir el análisis desde los registros produce exactamente el mismo informe (mismas cifras y la misma
  decisión de la regla de rescate).
- **SC-004** El informe de estimación contiene los tres efectos con intervalo, las métricas por grupo de turno, las
  estadísticas de corrección y el desglose tras turno correcto o erróneo para las cuatro configuraciones sobre la misma
  muestra.
- **SC-005** El gasto real de cada ejecución no supera el límite fijado por la autora, y la estimación previa contempla
  la corrección como cota superior.
- **SC-006** La decisión sobre el rescate queda anotada en `research.md` antes de cualquier ejecución sobre el grupo de
  rescate, con el resultado de la regla de FR-013.
- **SC-007** Si hay confirmación, el registro previo está en un commit anterior a la primera ejecución sobre el grupo de
  rescate y el informe nombra los criterios G′ que fallan.
- **SC-008** La sección del capítulo IV compila sin cifras escritas a mano.

## Assumptions

- El grupo de ajuste de 003 (16 bases) registra una capacidad de 103 diálogos de 4 o más turnos y 122 de 3 turnos
  (`s2_grupos_s2026.json`); la muestra de estimación será, por tanto, unas dos veces la de ajuste de S2, con un
  intervalo más estrecho que el de la iteración 0 pero más ancho que el de la confirmación de S2: suficiente para la
  regla de FR-013, no para confirmar. El tamaño exacto y su error típico los calcula el *script* al construir la muestra.
- El coste por turno de las configuraciones agénticas está entre 1 y 2 veces el de su par de una llamada, según la
  tasa de corrección; el gasto total de US2 es del orden de décimas de dólar con el modelo principal (se confirma con la
  estimación del arnés antes de ejecutar).
- La corrección ante resultado vacío puede alterar consultas correctas; la regla de FR-004 y la estadística de
  correcciones de correcto a incorrecto (FR-012) lo hacen visible. Si resultara dañina, se reporta; no se cambia la
  regla durante el sprint.
- El grupo de rescate tiene capacidad para n = 364 (capacidad registrada en `s2_grupos_s2026.json`); si no, n se reduce
  a lo que permita y se registra la diferencia mínima detectable.
- La interacción del diseño 2 × 2 tiene poca potencia con estos tamaños; se reporta como estimación, no como contraste.

## Trazabilidad con 001 y 003

| Elemento de este sprint             | Origen                                   | Relación                                                        |
|-------------------------------------|------------------------------------------|-----------------------------------------------------------------|
| Bucle de ejecución y una corrección | 001, configuración A (reintento)         | Núcleo mínimo de A; las herramientas llegan en el resto de S3   |
| Estado y subesquema                 | 003, C-min congelada                     | Se reutilizan sin cambios                                       |
| Rescate                             | 003/FR-015, T051                         | Única ronda; se activa solo con la regla de FR-013              |
| Autonomía acotada                   | Constitución, D-A3                       | El modelo solo decide cómo corregir; orden de pasos fijo        |
| Atribución de efectos               | Constitución, principio IV               | Cada efecto se mide frente a la configuración sin el componente |
