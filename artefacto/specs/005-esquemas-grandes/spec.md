# Feature Specification: Esquemas grandes: el estado explícito del esquema dentro del agente mínimo, medido en tokens por turno con EX no inferior

**Feature Branch**: `005-esquemas-grandes` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-12-02

**Status**: Aprobada por la autora (2026-12-02), con las tres aclaraciones resueltas; lista para `speckit-plan` tras la
enmienda del principio IV

**Input**: Sprint S4 del Hito 2, según la replanificación aprobada por la autora el 2026-12-02 (`PLAN_FASES.md`, fila
18). S3 (`specs/004-mvp-agente/research.md`, R15) estimó un efecto del flujo agéntico de +1,44 pp, pero en SParC, cuyos
esquemas son pequeños, el estado no tiene margen para rendir: casi todo el esquema cabe en la instrucción y restringirlo
apenas cambia la entrada. Este sprint mide el estado donde su mecanismo debería importar, en esquemas grandes, dentro
del agente mínimo de 004.

**Convenciones.** Cada requisito lleva su tipo según el principio II de la constitución (2.1.0) e indica, cuando
procede, el requisito de 001, 003 o 004 del que es análogo («004/FR-0xx»). Las cifras de S2 y S3 citadas proceden de
los informes versionados en `resultados/`; ninguna cifra de este documento sustituye a las que produzcan los *scripts*.

## Contexto y alcance

**Qué aporta este incremento.** El aporte principal de la tesis pasa a ser el agente con estado explícito del esquema.
El estado restringe, en cada turno, el esquema que recibe el modelo al subesquema relevante para el diálogo; en una base
de cinco tablas esa restricción ahorra poco, pero en una de cien tablas debería reducir mucho la entrada sin perder
exactitud. La pregunta del sprint es, por tanto, de eficiencia con exactitud no inferior:

| Contraste                        | Medida principal                                 | Condición                                        |
|----------------------------------|--------------------------------------------------|--------------------------------------------------|
| (A-min + estado) frente a A-min  | Tokens de entrada por turno (todas las llamadas) | EX en t ≥ 2 no inferior, con margen δ fijado antes |

**Dos ajustes de evaluación.**

- **(a) SParC ampliado, evaluación principal.** Los diálogos de SParC (*train*) se ejecutan sobre una copia de su base
  ampliada con tablas de distracción tomadas de otras bases, con el nombre de cada tabla prefijado por su base de
  origen, como en SpiderUnion de CRUSH4SQL (Kothyari et al., EMNLP 2023, DOI 10.18653/v1/2023.emnlp-main.868, clave
  `Kothyari2023CRUSH4SQL`). La pregunta, el SQL de referencia, la evaluación oficial y el arnés no cambian; solo crece
  el esquema. Tiene registro previo y compuerta.
- **(b) EHR-SeqSQL, exploratorio y sin veredicto.** Conjunto multiturno con 17 tablas en una sola base clínica (Ryu et
  al., Findings ACL 2024, DOI 10.18653/v1/2024.findings-acl.971, clave `Ryu2024EHRSeqSQL`). Su repositorio no declara
  licencia y la base deriva de MIMIC-III; por eso solo se publican cifras agregadas, no se redistribuyen datos ni
  salidas por turno, y la restricción se declara como limitación (decisión de la autora del 2026-12-02).

**Naturaleza de la evidencia.** La estimación en el grupo de ajuste es exploratoria. El veredicto lo da solo la
confirmación con registro previo sobre el grupo de confirmación, con diálogos no usados en la confirmación de S2. El
grupo de rescate de 003 sigue sin tocar. SParC *dev* no se usa (queda para S8). Ningún resultado se presenta como
eficacia del agente completo (S5).

**Dentro del alcance:** la construcción reproducible de las bases ampliadas y su comprobación; la reutilización sin
cambios de A0, C-min, A-min y A-min + estado congeladas en 003 y 004; la medida de tokens por turno; a lo sumo una
iteración de ajuste de los candidatos de C-min si la coincidencia léxica pierde recuerdo en esquemas grandes; la
estimación en el grupo de ajuste; el registro previo, la confirmación y el informe de la compuerta; la ejecución
exploratoria en EHR-SeqSQL; la actualización de la tesis al cerrar el sprint.

**Fuera del alcance** (sprints posteriores): las herramientas del agente A completo y el estado como herramienta (S5);
el referente R (S6); el piloto con usuarios (S7, sujeto a D-A2); la evaluación final en SParC *dev* (S8); un segundo
modelo, salvo decisión expresa de la autora; cambios en los *prompts*, la instrucción de corrección o las muestras
congelados en 003 y 004.

## Clarifications

### Session 2026-12-02

- Q: ¿Niveles de ampliación? → A: Tres, de unas 20, 50 y 100 tablas en total por base, anidados y con semilla
  (FR-002).
- Q: ¿Umbrales de la compuerta? → A: Margen de no inferioridad δ = 2 pp en EX en t ≥ 2 y reducción mínima de tokens de
  entrada por turno del 30 % (FR-012, FR-014).
- Q: ¿Qué nivel da el veredicto? → A: Solo el mayor (unas 100 tablas); los otros dos son descriptivos (FR-012).

## User Scenarios & Testing *(mandatory)*

La actora es la autora de la tesis, que necesita evidencia controlada de que el estado reduce la entrada del agente en
esquemas grandes sin perder exactitud, con el menor gasto posible y sin tocar el grupo de rescate ni SParC *dev*.

### User Story 1 - Construir las bases ampliadas y comprobarlas sin modelo (Priority: P1)

La autora necesita, para cada base de SParC usada y cada nivel de ampliación, una copia ampliada con tablas de
distracción, generada con semilla, en la que el SQL de referencia de todos los turnos devuelva el mismo resultado que en
la base original, y poder ejecutar las cuatro configuraciones sobre ella con el modelo simulado.

**Why this priority**: Sin bases ampliadas válidas no hay medida; y si el SQL de referencia cambiara de resultado, la
EX dejaría de ser comparable con S2 y S3.

**Independent Test**: Construir las bases ampliadas de una muestra pequeña, ejecutar los SQL de referencia en la base
original y en la ampliada y comparar los resultados; ejecutar las cuatro configuraciones con el modelo simulado y
comprobar que los registros incluyen los tokens por llamada y el tamaño del esquema recibido.

**Acceptance Scenarios**:

1. **Given** una base de SParC y un nivel de ampliación, **When** se construye su copia ampliada con la semilla fijada,
   **Then** contiene todas sus tablas originales intactas más las tablas de distracción prefijadas con su base de
   origen, sin colisiones de nombre ni claves foráneas hacia las tablas originales.
2. **Given** la misma semilla, **When** se reconstruye, **Then** las bases ampliadas son idénticas (mismo listado de
   tablas y misma huella de contenido).
3. **Given** todos los turnos de la muestra, **When** se ejecuta su SQL de referencia en la base original y en la
   ampliada, **Then** el resultado coincide en el 100 % de los turnos; un turno que no coincida detiene la construcción.
4. **Given** una ejecución simulada de A-min + estado sobre una base ampliada, **When** termina, **Then** el registro de cada turno incluye el subesquema
   recibido con su número de tablas, y la procedencia del estado es del 100 %.

---

### User Story 2 - Estimar en el grupo de ajuste por nivel de ampliación (Priority: P2)

La autora necesita, con el modelo principal y sobre la muestra de ajuste de S3, los tokens por turno, la EX y el
recuerdo del subesquema de las cuatro configuraciones en cada nivel de ampliación, para fijar el margen δ y el tamaño de
la confirmación con datos y decidir si hace falta ajustar los candidatos de C-min.

**Why this priority**: Fija con datos lo que el registro previo necesita (variabilidad de los tokens y de la EX) y
detecta pronto si la coincidencia léxica falla en esquemas grandes.

**Independent Test**: Ejecutar las configuraciones en el grupo de ajuste y comprobar que el informe contiene, por nivel,
los tokens por turno con intervalo, la EX y su diferencia con intervalo, el recuerdo del subesquema y el coste.

**Acceptance Scenarios**:

1. **Given** la muestra de ajuste de S3 y un nivel de ampliación, **When** se ejecutan las configuraciones, **Then** el
   informe da para cada una los tokens de entrada por turno, la EX en t ≥ 2, QM, IM, coste y llamadas por turno.
2. **Given** el informe, **When** el recuerdo del subesquema de A-min + estado cae por debajo del umbral de FR-010 en
   algún nivel, **Then** se autoriza una única iteración de ajuste de los candidatos y se repite la estimación solo
   para A-min + estado.
3. **Given** el informe de ajuste, **When** se prepara la confirmación, **Then** el tamaño de la muestra se calcula con
   la variabilidad observada y el margen δ elegido, y la diferencia mínima detectable queda escrita.

---

### User Story 3 - Registro previo y compuerta en el grupo de confirmación (Priority: P3)

La autora necesita un veredicto confirmatorio sobre la hipótesis principal en el ajuste (a), con criterios fijados en
un commit anterior a la primera ejecución.

**Why this priority**: Es la única evidencia con veredicto del sprint y la que sostiene el aporte principal de la tesis.

**Independent Test**: Comprobar que el commit del registro previo precede a la primera ejecución sobre el grupo de
confirmación y que el informe de la compuerta nombra cada criterio con su resultado.

**Acceptance Scenarios**:

1. **Given** el registro previo (margen δ, reducción mínima de tokens, nivel del veredicto, n, semilla, criterios),
   **When** se ejecuta la confirmación, **Then** la muestra se toma solo de diálogos del grupo de confirmación no
   usados en la confirmación de S2.
2. **Given** los registros de la confirmación, **When** se calcula el informe, **Then** da la reducción de tokens con
   intervalo, la diferencia de EX con intervalo frente a −δ y el resultado de cada criterio de la compuerta.
3. **Given** un criterio que falla, **When** se cierra el informe, **Then** el resultado se reporta como negativo o no
   concluyente, sin segunda ronda ni cambio de criterios.

---

### User Story 4 - Ejecución exploratoria en EHR-SeqSQL (Priority: P4)

La autora necesita saber si el patrón de (a) aparece en un esquema clínico real de 17 tablas, sin veredicto y sin
redistribuir datos.

**Why this priority**: Aporta validez externa a la tesis sin depender de él; si los datos no se pueden obtener o el
gasto no cabe, el sprint se cierra sin esta historia.

**Independent Test**: Ejecutar A-min y A-min + estado sobre una muestra del *test* aleatorio de EHR-SeqSQL y comprobar
que lo versionado contiene solo cifras agregadas.

**Acceptance Scenarios**:

1. **Given** la base y el *test* aleatorio de EHR-SeqSQL descargados fuera del repositorio, **When** se ejecutan A-min y
   A-min + estado, **Then** el informe da tokens por turno y EX por configuración, con intervalo y etiqueta de
   exploratorio.
2. **Given** el repositorio tras la ejecución, **When** se revisa lo versionado, **Then** no contiene preguntas, SQL ni
   filas de EHR-SeqSQL, solo agregados.

---

### User Story 5 - Cierre del sprint y documentos vivos (Priority: P5)

La autora necesita la sección del capítulo IV de la tesis, el `README.md` y `PLAN_FASES.md` al día, con cada cifra
generada por *script*.

**Why this priority**: Cierra el sprint según las reglas del repositorio (documentos vivos en el mismo commit).

**Independent Test**: Regenerar las macros y compilar la tesis sin referencias indefinidas ni cifras escritas a mano.

**Acceptance Scenarios**:

1. **Given** los informes de US2–US4, **When** se ejecuta el *script* de cifras del sprint, **Then** se generan las
   macros y la tesis compila.

---

### Edge Cases

- Una tabla de distracción con el mismo nombre que una original o que otra distracción: el prefijo de la base de origen
  lo evita; si aun así colisiona, la construcción se detiene.
- Bases de origen con datos grandes: las tablas de distracción se copian con sus datos para que el SQL generado que las
  use se ejecute; si el tamaño de la copia supera un límite fijado en el plan, se usa la misma tabla con sus filas
  truncadas y se registra.
- Un SQL generado que usa una tabla de distracción: es un error de vinculación legítimo, se ejecuta y se evalúa como
  cualquier otro; el informe cuenta cuántos turnos usan tablas de distracción por configuración.
- La evaluación de QM con el esquema ampliado: el analizador oficial debe conocer las tablas prefijadas; si no las
  analiza, QM se calcula solo para los turnos analizables y se informa la tasa.
- Esquemas ampliados que no caben en la ventana del modelo: no debería ocurrir con los niveles elegidos; si ocurre, el
  turno se registra como no ejecutado y cuenta como error para la EX.
- EHR-SeqSQL: turnos sin SQL de referencia o marcados como sin respuesta se excluyen y se cuentan; si la evaluación
  oficial de Spider no analiza su SQL, solo se reporta EX.

## Requirements *(mandatory)*

### Functional Requirements

**Bases ampliadas (ajuste a)**

- **FR-001** [Diseño de evaluación] El sistema MUST construir, para cada base usada y cada nivel de ampliación, una
  copia de la base con todas sus tablas originales intactas más tablas de distracción tomadas de otras bases de SParC
  *train* de los grupos de ajuste y de confirmación (nunca del grupo de rescate), con el nombre prefijado por la base de
  origen, sus datos copiados y sin claves foráneas hacia las tablas originales.
- **FR-002** [Diseño de evaluación] Los niveles de ampliación MUST ser
  tres, de unas 20, 50 y 100 tablas en total por base (decisión de la autora, 2026-12-02); la elección
  de las tablas de distracción MUST ser determinista con la semilla 2026 y anidada (el nivel mayor contiene las tablas
  del menor), para que las diferencias entre niveles se deban solo al tamaño.
- **FR-003** [Diseño de evaluación] La construcción MUST comprobar que el SQL de referencia de cada turno usado devuelve
  el mismo resultado en la base original y en la ampliada, y detenerse si algún turno no coincide; el informe de la
  comprobación se versiona.
- **FR-004** [Diseño de evaluación] La evaluación oficial (EX y QM) y el arnés MUST ser los de S2 y S3, con el esquema
  ampliado como esquema de la base; el SQL de referencia y la pregunta no cambian.

**Configuraciones**

- **FR-005** [Diseño de evaluación; principio IV] A0, C-min, A-min y A-min + estado MUST reutilizarse como se congelaron
  en 003 y 004 (mismos *prompts*, instrucción de corrección, parámetros del estado y restricción), con el esquema
  ampliado como única diferencia de entrada, salvo la iteración de FR-010.
- **FR-006** [Diseño de evaluación] A-min y A0 MUST recibir el esquema ampliado completo; C-min y A-min + estado, el
  subesquema que produce el estado. A0 y C-min actúan como referencias de una sola llamada.

**Medidas**

- **FR-007** [Diseño de evaluación] El arnés MUST registrar por llamada los tokens de entrada y de salida que informe la
  API, y por turno su suma sobre todas las llamadas (generación y corrección), además del número de tablas y columnas
  del esquema recibido.
- **FR-008** [Diseño de evaluación] La métrica principal MUST ser la razón de tokens de entrada por turno de A-min +
  estado frente a A-min, con intervalo al 95 % por *bootstrap* pareado por diálogo (10 000 réplicas, semilla 2026),
  junto con la diferencia de EX en t ≥ 2 y su intervalo.
- **FR-009** [Diseño de evaluación] El informe MUST dar, por configuración y nivel, la EX en t ≥ 2, QM, IM, coste y
  llamadas por turno, la tasa de corrección, el recuerdo del subesquema (G1(b)) y el número de turnos cuyo SQL usa
  tablas de distracción.

**Candidatos de C-min**

- **FR-010** [Innovador] Si en el grupo de ajuste el recuerdo del subesquema de A-min + estado cae por debajo del 95 %
  en algún nivel, se MUST permitir una única iteración de ajuste de la búsqueda de candidatos (p. ej., similitud por
  *embeddings* calculada sin GPU ni entrenamiento), registrada antes de la confirmación; si no cae, los candidatos
  léxicos se mantienen.

**Protocolo**

- **FR-011** [Diseño de evaluación] La estimación MUST hacerse sobre la muestra de ajuste de S3
  (`s2_tuning_s2026_n225.json`), sin veredicto.
- **FR-012** [Diseño de evaluación] El registro previo MUST fijar, en un commit anterior a la primera ejecución sobre el
  grupo de confirmación, el margen de no inferioridad δ = 2 pp en EX en t ≥ 2, la reducción mínima de tokens
  del 30 %, el nivel que da el veredicto (el mayor, unas 100 tablas; los otros dos son descriptivos y no tienen
  corrección por multiplicidad), el tamaño de la muestra, la semilla y los criterios.
- **FR-013** [Diseño de evaluación] La muestra de confirmación MUST tomarse solo de diálogos del grupo de confirmación
  no usados en `s2_confirmation_s2026_n364.json`; el grupo de rescate y SParC *dev* no se usan.
- **FR-014** [Diseño de evaluación] La compuerta MUST superarse solo si el límite superior del intervalo de la razón de
  tokens queda por debajo de 1 menos la reducción mínima fijada (p. ej., < 0,70 para una reducción del 30 %) y el límite inferior del intervalo de la diferencia de EX queda
  por encima de −δ; además MUST mantenerse G1(b) ≥ 95 % y la procedencia del estado al 100 %, como en 004. El resultado se reporta sea
  cual sea, sin segunda ronda.

**Ajuste (b)**

- **FR-015** [Diseño de evaluación] Se MUST ejecutar A-min y A-min + estado sobre una muestra con semilla del *test*
  aleatorio de EHR-SeqSQL, con el mismo arnés, e informar tokens por turno y EX con intervalo, etiquetados como
  exploratorios.
- **FR-016** [Restricción] Los datos, la base y las salidas por turno de EHR-SeqSQL MUST quedar fuera del repositorio
  (ignorados por git); solo se versionan cifras agregadas y la procedencia (URL, fecha y huella de los archivos).

**Gasto y reproducibilidad**

- **FR-017** [Restricción] Cada ejecución con modelo real MUST tener una estimación previa del arnés y un límite en USD
  fijado por la autora; la ejecución se detiene al alcanzarlo.
- **FR-018** [Restricción] Toda cifra de la tesis MUST salir de un *script* de cifras del sprint; repetir el análisis
  desde los registros MUST dar el mismo informe.

### Key Entities

- **Base ampliada:** base original más tablas de distracción para un nivel; tiene semilla, lista de tablas con su base
  de origen, huella de contenido y resultado de la comprobación del SQL de referencia.
- **Nivel de ampliación:** número total de tablas por base (o de tablas añadidas) y conjunto anidado de distracciones.
- **Registro de tokens:** tokens de entrada y salida por llamada y su suma por turno, con el tamaño del esquema recibido.
- **Informe de estimación por nivel:** métricas por configuración y nivel, razón de tokens y diferencia de EX con
  intervalo, recuerdo del subesquema y decisión sobre FR-010.
- **Registro previo e informe de la compuerta:** criterios de FR-012 y FR-014 y su resultado.
- **Informe exploratorio de EHR-SeqSQL:** agregados por configuración, con procedencia de los datos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** El SQL de referencia devuelve el mismo resultado en la base original y en la ampliada en el 100 % de los
  turnos usados, en todos los niveles.
- **SC-002** Reconstruir las bases ampliadas con la misma semilla produce las mismas huellas.
- **SC-003** El informe de ajuste contiene, para las cuatro configuraciones y cada nivel, las medidas de FR-009 y la
  razón de tokens con intervalo.
- **SC-004** El registro previo está en un commit anterior a la primera ejecución sobre el grupo de confirmación, y el
  informe de la compuerta nombra cada criterio con su resultado.
- **SC-005** La procedencia del estado es del 100 % en todas las ejecuciones de A-min + estado.
- **SC-006** El gasto real de cada ejecución no supera el límite fijado por la autora.
- **SC-007** Lo versionado de EHR-SeqSQL contiene solo agregados y procedencia.
- **SC-008** La sección del capítulo IV compila sin cifras escritas a mano y sin referencias indefinidas.

## Assumptions

- En SParC *train* las bases tienen pocas tablas (del orden de cinco); con niveles del orden de decenas de tablas, la
  diferencia de entrada entre A-min y A-min + estado debería crecer con el nivel, y la EX de A-min debería bajar por la
  vinculación más difícil. Ambas cosas son hipótesis que mide el sprint, no supuestos de diseño.
- El grupo de confirmación registra una capacidad de 377 diálogos de 4 o más turnos y 816 de 3 turnos
  (`s2_grupos_s2026.json`); descontados los 364 de S2, queda capacidad para una confirmación del mismo orden. El tamaño
  exacto lo calcula el *script* de potencia con la variabilidad del ajuste.
- El gasto crece con el nivel porque A0 y A-min reciben el esquema completo. Para contenerlo, en la confirmación solo se
  ejecutan A-min y A-min + estado en el nivel o niveles del veredicto; A0 y C-min se ejecutan en el ajuste como
  referencias. La estimación del arnés da la cifra antes de cada ejecución.
- La API del modelo principal informa los tokens de entrada y de salida por llamada; si no, se cuentan con el
  tokenizador del proveedor y se declara.
- EHR-SeqSQL y la base de EHRSQL se pueden descargar sin acceso acreditado; si no, US4 se omite y se declara.
- La replanificación retira B1 y B2 como configuraciones; la enmienda correspondiente del principio IV de la
  constitución y de la especificación paraguas 001 se hace aparte, antes de `speckit-plan`, y no forma parte de este
  sprint.

## Trazabilidad con 001, 003 y 004

| Elemento de este sprint             | Origen                                   | Relación                                                        |
|-------------------------------------|------------------------------------------|-----------------------------------------------------------------|
| A-min y A-min + estado              | 004, congeladas                          | Se reutilizan sin cambios; solo cambia el esquema de entrada    |
| Estado y subesquema                 | 003, C-min                               | Se mide donde la restricción puede ahorrar entrada              |
| *Embeddings* para candidatos        | 001, previsto para S4                    | Solo si el recuerdo cae (FR-010), una iteración                 |
| Grupos de ajuste y confirmación     | 003, `s2_grupos_s2026.json`              | Ajuste reutilizado; confirmación con diálogos no usados en S2   |
| Grupo de rescate                    | 003/FR-015                               | Sigue sin tocar                                                 |
| Ampliación con distracciones        | CRUSH4SQL (SpiderUnion)                  | Precedente del método, con prefijo de la base de origen         |
