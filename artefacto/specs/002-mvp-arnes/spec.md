# Feature Specification: MVP — arnés de evaluación multiturno con la configuración P

**Feature Branch**: `002-mvp-arnes` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-11-04

**Status**: Aprobada (aclarada el 2026-11-25; base de plan.md y tasks.md)

**Input**: Sprint S1 del Hito 2 (`PLAN_FASES.md`, fase 15). Primer incremento funcional del artefacto especificado en
[`001-agente-estado-esquema/spec.md`](../001-agente-estado-esquema/spec.md) (especificación paraguas aprobada): el arnés
de evaluación multiturno y la configuración P, ejecutados de extremo a extremo sobre una muestra de 20 diálogos de SParC
*train*.

**Convenciones.** Cada requisito lleva su tipo según el principio II de la constitución (2.0.0) e indica el requisito
o criterio de la especificación 001 que implementa («001/FR-0xx»). Las cifras de la RSL que justifican esos requisitos
están en 001 y no se repiten aquí.

## Contexto y alcance

**Qué aporta este incremento.** El arnés es la pieza que todas las configuraciones comparten (P, R, A, B1, B2 y C):
carga los diálogos, conduce cada diálogo turno a turno con historial predicho, ejecuta el SQL, calcula las métricas y
registra cada ejecución. La configuración P (piso) es la más simple de las seis —una llamada al modelo por turno, sin
ejemplos ni herramientas—, de modo que este incremento valida el arnés completo sin mezclar sus errores con los del
agente.

**Dentro del alcance:** el arnés de evaluación y la configuración P (001/FR-024, solo P); una muestra fija de 20
diálogos de SParC *train*; una interfaz web local mínima para revisar ejecuciones y lanzarlas (US4), que usa las mismas
funciones que la línea de órdenes.

**Fuera del alcance** (sprints posteriores): configuraciones R, A, B1, B2 y C; estado del esquema; herramientas del
agente; vinculación; ejemplos *few-shot*; reintento ante errores; piloto y ajuste de parámetros; evaluación en SParC dev;
repeticiones para estimar la variabilidad; análisis estadístico de hipótesis; en la interfaz, conversar con el agente
con preguntas propias (demostración, a partir de S2), acceso remoto y varios usuarios.

## Clarifications

### Session 2026-11-25

- Q: ¿La entrada de P incluye solo las preguntas anteriores o también el SQL predicho para ellas? → A: Solo las
  preguntas anteriores, la pregunta actual y el esquema (001/FR-024); el historial predicho se exige en la entrada del
  turno que construye y registra el arnés, de la que cada configuración toma lo que usa.
- Q: ¿Los resultados por turno se agrupan como en la evaluación oficial de SParC o se reportan por cada número de
  turno? → A: Grupos oficiales (turnos 1, 2, 3, 4 y > 4), con el número de turnos de cada grupo.
- Q: ¿El arnés detiene una ejecución por sí solo al alcanzar un límite de coste en USD fijado al lanzarla? → A: Sí;
  límite fijo en USD al lanzar; al alcanzarlo la ejecución se detiene y puede reanudarse.
- Q: ¿Cómo se representa el esquema de la base en el *prompt*? → A: Sentencias `CREATE TABLE` de la propia base, con
  claves primarias y foráneas, sin filas de ejemplo; el mismo texto para todas las configuraciones.
- Q: ¿Cómo se seleccionan los 20 diálogos de *train*? → A: Al azar con la semilla registrada, como máximo un diálogo por
  base (20 bases distintas).
- Q: ¿Incluye el MVP una interfaz de usuario? → A: Sí (decisión de la autora, 2026-11-25): interfaz web local mínima
  para revisar ejecuciones y lanzarlas con estimación y límite de coste (US4, prioridad P4); la línea de órdenes sigue
  siendo la referencia. Flujo aprobado (15b.2): interfaz en español; abre en la lista de ejecuciones; pestañas por
  configuración; la configuración de la pestaña activa se preselecciona al lanzar.

## User Scenarios & Testing *(mandatory)*

Actores: la **investigadora**, que ejecuta y revisa las evaluaciones, y el **guion del *benchmark***, que presenta las
preguntas de cada diálogo en orden. No hay usuarios reales (D-A2).

### User Story 1 - Evaluar la configuración P sobre una muestra de SParC (Priority: P1)

La investigadora lanza, con una sola orden, la evaluación de la configuración P sobre la muestra de 20 diálogos de
SParC *train*. Para cada diálogo, el sistema presenta las preguntas en orden; en cada turno, P recibe todas las
preguntas anteriores del diálogo, la pregunta actual y el esquema completo de la base, y produce una consulta SQL, que
se ejecuta sobre la base. La consulta producida en cada turno pasa a formar parte de la entrada del turno siguiente que
construye el arnés (P no la usa; las configuraciones de los sprints siguientes sí); nunca se usa la consulta de
referencia como historial. Al terminar, la investigadora dispone de QM, IM y EX agregadas y
por grupo de turno.

**Why this priority**: es el recorrido mínimo que demuestra que el arnés funciona de extremo a extremo; todas las demás
configuraciones se evaluarán con este mismo recorrido.

**Independent Test**: lanzar la evaluación de P sobre la muestra y comprobar que se obtienen las métricas agregadas y
por turno de los 20 diálogos, y que el registro muestra que cada turno usó el historial predicho.

**Acceptance Scenarios**:

1. **Given** la muestra de 20 diálogos, **When** se lanza la evaluación de P, **Then** cada turno de cada diálogo
   produce una consulta (o un fallo registrado) y se obtienen QM, IM y EX agregadas.
2. **Given** un diálogo de n turnos, **When** el arnés construye la entrada del turno t + 1, **Then** esa entrada
   contiene la consulta producida en el turno t y nunca la de referencia, y queda registrada; el *prompt* de P contiene
   solo las preguntas anteriores, la pregunta actual y el esquema.
3. **Given** una evaluación terminada, **When** se consultan los resultados, **Then** QM y EX aparecen desglosadas por
   número de turno (curva de degradación), en los grupos oficiales 1, 2, 3, 4 y > 4, con el número de turnos de cada
   grupo.
4. **Given** una consulta que falla al ejecutarse, **When** el turno termina, **Then** el turno cuenta como incorrecto
   en EX, el error queda registrado y el diálogo continúa con esa consulta como historial.

---

### User Story 2 - Coste estimado y registro completo de cada ejecución (Priority: P2)

Antes de lanzar una evaluación, la investigadora obtiene una estimación de su coste y decide si continuar. Después,
dispone de un registro de la ejecución: modelo, versión, fecha, parámetros de decodificación, semilla, muestra usada y,
por turno, *tokens* de entrada y salida, latencia y coste.

**Why this priority**: el coste y el registro son indicadores de evaluación que la RSL encuentra poco reportados
(001/FR-016, FR-017) y condición para elegir el modelo y el presupuesto finales (decisión E7, sprint S6).

**Independent Test**: solicitar la estimación de coste de la evaluación de P y, tras ejecutarla, comprobar que el
registro contiene todos los campos y que el coste real puede compararse con el estimado.

**Acceptance Scenarios**:

1. **Given** una evaluación planificada, **When** se solicita, **Then** se muestra su coste estimado antes de
   iniciarla y la investigadora puede cancelarla.
2. **Given** una ejecución lanzada con un límite de coste, **When** el coste acumulado alcanza el límite, **Then** la
   ejecución se detiene sin perder los turnos registrados y puede reanudarse.
3. **Given** una evaluación terminada, **When** se revisa su registro, **Then** contiene modelo, versión, fecha,
   parámetros de decodificación, semilla, muestra y, por turno, *tokens*, latencia y coste.

---

### User Story 3 - Verificar y reproducir las métricas (Priority: P3)

La investigadora comprueba que el cálculo de métricas es correcto y reproducible: si se evalúan como predicciones las
propias consultas de referencia, todas las métricas valen el 100 %; y si se recalculan las métricas a partir de las
predicciones ya registradas, se obtienen exactamente los mismos valores sin volver a llamar al modelo.

**Why this priority**: garantiza que las cifras que llegarán a la tesis proceden de un cálculo verificado
(principio V) y comparable con los resultados publicados en SParC.

**Independent Test**: ejecutar la comprobación con las consultas de referencia como predicciones y, por separado,
recalcular las métricas de una evaluación registrada.

**Acceptance Scenarios**:

1. **Given** las consultas de referencia de la muestra usadas como predicciones, **When** se calculan las métricas,
   **Then** QM, IM y EX valen el 100 %.
2. **Given** una evaluación registrada, **When** se recalculan sus métricas sin llamar al modelo, **Then** los valores
   coinciden exactamente con los registrados.
3. **Given** la misma semilla, **When** se vuelve a seleccionar la muestra, **Then** se obtienen los mismos 20
   diálogos.

---

### User Story 4 - Revisar y lanzar ejecuciones desde una interfaz web local (Priority: P4)

La investigadora abre en su navegador una interfaz local. Ve la lista de ejecuciones con su estado, configuración,
modelo, métricas y coste, y puede filtrarla por configuración. Al abrir una ejecución, ve QM, IM y EX agregadas y por grupo de turno (curva de
degradación), el coste y los contadores de fallos, y la lista de diálogos de la muestra. Al abrir un diálogo, ve cada
turno: pregunta, consulta producida, consulta de referencia, resultado o error de la ejecución y si acertó en QM y EX.
Desde la interfaz también puede lanzar una ejecución: elige configuración, muestra y modelo, ve el coste estimado, fija
el límite en USD, confirma y sigue el avance turno a turno; si la ejecución se detiene, puede reanudarla.

**Why this priority**: facilita revisar errores turno a turno y operar el arnés sin memorizar órdenes, pero no añade
capacidad de evaluación: todo lo que hace ya existe en la línea de órdenes (US1–US3), por eso va al final.

**Independent Test**: con una ejecución registrada, abrir la interfaz y recorrer lista → ejecución → diálogo
comprobando que las cifras coinciden con el resumen; lanzar desde la interfaz una ejecución con un modelo simulado y
un límite bajo y comprobar que se detiene por el límite y puede reanudarse.

**Acceptance Scenarios**:

1. **Given** ejecuciones registradas, **When** se abre la interfaz, **Then** se listan con estado, configuración,
   modelo, fecha, QM, IM, EX y coste, con una pestaña por configuración (P, R, A, B1, B2, C) además de «Todas»; las
   configuraciones aún no construidas aparecen desactivadas.
2. **Given** una ejecución, **When** se abre su detalle, **Then** se muestran sus métricas agregadas y por grupo de
   turno (con el número de turnos de cada grupo), idénticas a las del resumen registrado, y su coste estimado y real.
3. **Given** un diálogo de una ejecución, **When** se abre, **Then** cada turno muestra pregunta, consulta producida,
   consulta de referencia, resultado o error y acierto en QM y EX.
4. **Given** el formulario de lanzamiento, **When** se eligen configuración, muestra y modelo, **Then** se muestra el
   coste estimado antes de lanzar, y no se puede lanzar sin un límite en USD ni sin confirmar.
5. **Given** una ejecución lanzada desde la interfaz, **When** avanza, **Then** la interfaz muestra los turnos
   completados, el coste acumulado y el estado; si se detiene por el límite o por un error, ofrece reanudarla.

---

### Edge Cases

- **Respuesta del modelo sin SQL o vacía:** el turno cuenta como incorrecto, se registra la respuesta y el diálogo
  continúa con una consulta vacía como historial.
- **Consulta no ejecutable** (error de sintaxis o de esquema): el turno es incorrecto en EX; no hay reintento en P;
  el error se registra.
- **Consulta que no se puede analizar para QM:** se registra como no coincidente y se cuenta el caso.
- **Fallo transitorio del proveedor del modelo** (límite de uso, tiempo de espera): se reintenta la llamada de forma
  transparente, sin contarla como un intento del agente, y cada reintento queda registrado; si no se recupera, la
  ejecución se detiene sin perder los turnos ya registrados.
- **Ejecución interrumpida:** puede reanudarse desde el último turno registrado sin repetir llamadas ya pagadas.
- **Consulta de larga duración:** la ejecución sobre la base tiene un límite de tiempo; si se supera, el turno cuenta
  como incorrecto en EX.
- **Contexto que crece con los turnos:** en P el historial completo se concatena (es su definición); si una entrada
  supera el límite de contexto del modelo, el turno se registra como fallo, no se trunca en silencio.
- **Interfaz con una ejecución ya en curso:** no se permite lanzar una segunda ejecución a la vez; la interfaz muestra
  la que está en curso.
- **Interfaz sin clave del proveedor:** la revisión funciona; el lanzamiento se desactiva con un aviso.
- **Interfaz cerrada durante una ejecución:** la ejecución continúa o queda reanudable; al volver a abrir la interfaz,
  se muestra su estado real leído del registro.

## Requirements *(mandatory)*

### Functional Requirements

**Configuración P**

- **FR-001** [Diseño de evaluación; 001/FR-024, solo P] El sistema MUST incluir la configuración P: en cada turno, una
  sola llamada al modelo con todas las preguntas anteriores del diálogo concatenadas, la pregunta actual y el esquema
  completo de la base, que produce el SQL del turno directamente; sin ejemplos *few-shot*, sin herramientas, sin
  vinculación explícita y sin reintento.
- **FR-002** [Ingeniería] El arnés MUST tratar la configuración como un componente intercambiable con una interfaz
  común (entrada del turno → SQL), de modo que las configuraciones de los sprints siguientes (R, A, B1, B2, C) se
  evalúen con el mismo arnés sin modificarlo.

**Datos**

- **FR-003** [Ingeniería] El sistema MUST cargar los diálogos, los esquemas y las bases de SParC desde la copia local
  de la versión oficial, sin modificarla.
- **FR-003b** [Diseño de evaluación] El esquema completo de cada base MUST presentarse al modelo como las sentencias
  `CREATE TABLE` de la propia base SQLite, con claves primarias y foráneas y sin filas de ejemplo; el arnés MUST
  generar este texto una sola vez y entregarlo igual a todas las configuraciones.
- **FR-004** [Diseño de evaluación; 001/FR-019, separación de datos] La muestra del MVP MUST ser de 20 diálogos de
  SParC *train*, seleccionados al azar con una semilla registrada y como máximo uno por base (20 bases distintas); el
  conjunto dev no se usa en este incremento.

**Conducción del diálogo (arnés)**

- **FR-005** [Soporte RSL: brecha 2, «declarada»; 001/FR-013] Toda evaluación MUST usar historial predicho: la entrada
  del turno t + 1 que construye el arnés contiene las preguntas anteriores y las consultas producidas en los turnos
  1..t, nunca las de referencia, y se registra; cada configuración toma de ella lo que usa (P, solo las preguntas).
- **FR-006** [Ingeniería] El sistema MUST ejecutar la consulta de cada turno sobre la base del diálogo, con un límite
  de tiempo, y registrar el resultado o el error; un turno fallido no detiene el diálogo.

**Métricas**

- **FR-007** [Soporte RSL: brecha 1, «declarada»; 001/FR-015] El sistema MUST calcular QM (coincidencia exacta por
  pregunta), IM (diálogos con todas sus preguntas coincidentes) y EX (resultado de la ejecución igual al de la
  referencia), con el procedimiento de evaluación oficial de SParC, de modo que las cifras sean comparables con los
  resultados publicados.
- **FR-008** [Soporte RSL: brecha 2, «declarada»; 001/FR-014] El sistema MUST reportar QM y EX por número de turno,
  además de los agregados, con los grupos de la evaluación oficial de SParC (turnos 1, 2, 3, 4 y > 4) y el número de
  turnos de cada grupo.
- **FR-009** [Ingeniería: verificación] El sistema MUST ofrecer una comprobación del cálculo de métricas que evalúe
  las consultas de referencia como predicciones, y recalcular las métricas de una evaluación registrada sin llamar al
  modelo.

**Coste y registro**

- **FR-010** [Soporte RSL: indicador de coste; 001/FR-016] El sistema MUST registrar, por turno, los *tokens* de
  entrada y salida, la latencia y el coste en USD, y MUST estimar el coste de una evaluación antes de iniciarla y
  permitir cancelarla. Cada ejecución MUST lanzarse con un límite de coste en USD fijado por la investigadora; cuando
  el coste acumulado lo alcanza, la ejecución se detiene, conserva los turnos registrados y puede reanudarse (FR-013).
- **FR-011** [Soporte RSL: brecha 5, «declarada»; 001/FR-017] Cada ejecución MUST registrar modelo, versión, fecha,
  parámetros de decodificación, semilla y muestra usada.
- **FR-012** [Diseño de evaluación; 001/FR-018] La decodificación MUST ser determinista (temperatura 0) y todos sus
  parámetros MUST quedar fijados en el registro.
- **FR-013** [Ingeniería] Una evaluación MUST poder lanzarse con una sola orden y reanudarse tras una interrupción sin
  repetir llamadas ya registradas.

**Restricciones**

- **FR-014** [Decisión: D-A1] El sistema MUST usar un modelo accesible por API, sin entrenamiento ni ajuste; las
  credenciales de acceso MUST mantenerse fuera del repositorio.
- **FR-015** [Ingeniería: monorepo] Los registros completos de cada ejecución MUST quedar fuera del control de
  versiones; solo se versionan los resúmenes de métricas y coste.

**Interfaz web local (US4)**

- **FR-016** [Ingeniería] El sistema MUST ofrecer una interfaz web que solo escuche en la propia máquina y que lea los
  mismos registros y resúmenes que la línea de órdenes; MUST NOT mantener datos propios.
- **FR-017** [Ingeniería] La interfaz MUST listar las ejecuciones, filtrables por configuración (una pestaña por
  configuración y «Todas»; las no construidas, desactivadas), y mostrar, por ejecución, las métricas agregadas y
  por grupo de turno (FR-008), el coste estimado y real (FR-010) y los contadores de fallos, y, por diálogo, el detalle
  de cada turno (pregunta, consulta producida y de referencia, resultado o error, acierto en QM y EX).
- **FR-018** [Ingeniería] La interfaz MUST permitir lanzar y reanudar ejecuciones con las mismas reglas que la línea
  de órdenes: estimación previa, límite en USD obligatorio y confirmación explícita (FR-010, FR-013), y una sola
  ejecución en curso a la vez.
- **FR-019** [Ingeniería] La interfaz MUST mostrar el avance de una ejecución en curso (turnos completados, coste
  acumulado, estado) sin recargar la página manualmente.
- **FR-020** [Ingeniería; FR-014] La interfaz MUST NOT mostrar ni registrar las credenciales del proveedor.
- **FR-021** [Ingeniería] El aspecto de la interfaz MUST seguir los diseños aprobados por la autora (flujo, maquetas y
  sistema de diseño de la fase 15b), con tema claro y oscuro según la preferencia del sistema operativo, sin
  selector manual.

### Key Entities *(include if feature involves data)*

- **Diálogo**: secuencia de turnos de SParC sobre una base; tiene identificador, base y número de turnos.
- **Entrada del turno**: la que construye el arnés para cada configuración: preguntas anteriores, consultas producidas
  en los turnos anteriores (historial predicho), pregunta actual y esquema de la base (sentencias `CREATE TABLE`,
  FR-003b).
- **Turno**: pregunta, consulta producida, consulta de referencia, resultado o error de ejecución, métricas, *tokens*,
  latencia y coste.
- **Configuración**: componente que, dada la entrada de un turno, produce una consulta; en este incremento, solo P.
- **Muestra**: conjunto fijo de diálogos seleccionado con una semilla, como máximo uno por base.
- **Ejecución**: evaluación de una configuración sobre una muestra; registra modelo, versión, fecha, parámetros,
  semilla, coste estimado y real, y el detalle por turno.
- **Resumen de métricas**: QM, IM y EX agregadas y por grupo de turno (grupos oficiales 1, 2, 3, 4 y > 4) de una ejecución.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** (001/SC-001): El 100 % de los turnos evaluados usa historial predicho, verificable en el registro.
- **SC-002** (001/SC-002): Para la evaluación de P se reportan QM, IM y EX agregadas y por grupo de turno sobre los 20
  diálogos de la muestra.
- **SC-003** (001/SC-003): El 100 % de las ejecuciones tiene registro completo (modelo, versión, fecha, parámetros de
  decodificación, semilla, muestra y coste por turno) y una estimación de coste previa.
- **SC-004**: Evaluar las consultas de referencia como predicciones da el 100 % en QM, IM y EX sobre la muestra.
- **SC-005**: Recalcular las métricas de una ejecución registrada, sin llamar al modelo, reproduce exactamente sus
  valores; volver a seleccionar la muestra con la misma semilla da los mismos 20 diálogos.
- **SC-006**: El coste real de toda ejecución no supera el límite en USD fijado al lanzarla; al alcanzarlo, la
  ejecución se detiene y puede reanudarse sin repetir llamadas registradas.
- **SC-007**: La evaluación completa de P sobre la muestra se lanza con una sola orden y termina sin intervención
  manual cuando el proveedor del modelo está disponible.
- **SC-008**: Todas las cifras que muestra la interfaz (métricas, grupos de turno, coste) coinciden exactamente con
  las del resumen registrado de la ejecución, comprobado por pruebas automáticas de extremo a extremo.
- **SC-009**: Desde la interfaz, una ejecución se lanza, se sigue, se detiene por el límite y se reanuda sin usar la
  línea de órdenes, comprobado por pruebas automáticas de extremo a extremo con un modelo simulado.

## Assumptions

- **Datos:** SParC (*train* y dev, con SQL de referencia y bases SQLite) está descargado localmente
  (`datos_externos/sparc/`, no versionado) y su licencia permite el uso académico.
- **Evaluación oficial:** el procedimiento de evaluación de los autores de SParC puede obtenerse de su repositorio
  público y su licencia permite usarlo; se comprueba en el plan.
- **Modelo del MVP:** un modelo de Gemini accesible por API con la clave de la autora en un archivo de entorno no
  versionado. Esta elección vale solo para el MVP; el modelo base de la tesis y el presupuesto se fijan en el sprint S6
  (decisión E7).
- **Muestra en *train*:** el MVP no ajusta parámetros, pero se ejecuta sobre *train* para no usar los diálogos de
  evaluación antes del piloto (001/FR-019).
- **Determinismo del proveedor:** aun con temperatura 0, un modelo por API puede no ser determinista; por eso la
  reproducibilidad exigida aquí (SC-005) es la del cálculo de métricas y de la muestra, no la de las respuestas del
  modelo, cuya variabilidad se estima en el sprint S7 (001/SC-004b).
- **Sin pretensión de eficacia:** los resultados de P en el MVP son una comprobación del arnés, no un resultado de la
  tesis (principio IV).

## Trazabilidad con la especificación 001

| Esta especificación | 001 |
|---|---|
| FR-001 | FR-024 (P) |
| FR-004 | FR-019 (separación de datos) |
| FR-005 | FR-013 |
| FR-007 | FR-015 |
| FR-008 | FR-014 |
| FR-010 | FR-016 |
| FR-011 | FR-017 |
| FR-012 | FR-018 |
| FR-014 | Supuesto D-A1 |
| SC-001, SC-002, SC-003 | SC-001, SC-002, SC-003 |
