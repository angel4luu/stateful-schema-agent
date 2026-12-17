# Feature Specification: Restricciones heredadas: decidir qué restricciones del turno anterior siguen y editar el SQL previo

**Feature Branch**: `006-restricciones` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-12-08

**Status**: Aprobada por la autora (2026-12-08), con la aclaración Q1 resuelta; lista para `speckit-plan`

**Input**: Sprint S4b (iteración 4 del producto mínimo, MVP-4), aprobado por la autora el 2026-12-08 (`PLAN_FASES.md`,
fila 19) con el criterio de refinamiento de la tesis (§4.3.1): un componente con evidencia débil o nueva cuyo efecto
posible en los turnos t ≥ 2 alcanza el margen de 2 pp se prueba en una iteración del producto mínimo con su compuerta.
El análisis de diseño (`resultados/exploracion/diseno/`, tesis §4.3.6) asigna a esta iteración el manejo de las
restricciones heredadas.

**Convenciones.** Cada requisito lleva su tipo según el principio II de la constitución (3.1.0) e indica, cuando
procede, el requisito de 004 o 005 del que es análogo («005/FR-0xx»). Las cifras citadas proceden de los informes
versionados en `resultados/`; ninguna sustituye a las que produzcan los *scripts* del sprint.

## Contexto y alcance

**Qué problema ataca.** En el gate R21 (CoSQL *train*, unas 100 tablas por base), el error residual más frecuente de
Ag (A-min) y de Ag+E2 (A-min-estado-col) es la herencia del turno anterior, en dos sentidos opuestos:

- **Herencia sobrante:** la consulta conserva una tabla o una condición del turno anterior que la pregunta ya no pide
  (cota de mejora de EX en t ≥ 2 de Ag+E2: `diseno.json`, `cota_pp.herencia`).
- **Herencia omitida:** la consulta pierde una condición que la referencia conserva del turno anterior
  (`cota_pp.herencia_omitida`).

Los cambios de tema reales son raros (`diseno.json`, `ex_t2_por_tema.cambio_de_tema.n`), y un reinicio perfecto en
ellos recuperaría menos que el margen (`cota_pp.p1`). Por eso no se busca reiniciar el contexto, sino decidir, para
cada restricción heredada, si sigue.

**Qué se prueba (un solo módulo).** Antes de generar, el agente recibe la lista de restricciones del SQL del turno
anterior (tablas, condiciones del WHERE, agrupación y orden, columnas seleccionadas), obtenida sin modelo con el
analizador SQL del estado, y decide con la pregunta actual cuáles se conservan, cuáles se quitan y cuáles se cambian;
la generación parte del SQL previo y lo edita según esa decisión. El módulo combina dos clases de la revisión con
lectura de oportunidad: el análisis del discurso y la correferencia, y el SQL previo como base de edición.

| Contraste                                  | Medida principal | Condición                                            |
|--------------------------------------------|------------------|------------------------------------------------------|
| (Ag+E2 + módulo) frente a Ag+E2            | ΔEX en t ≥ 2     | Límite inferior del IC 95 % > 0 y menos errores de herencia |
| (Ag + módulo) frente a Ag                  | ΔEX en t ≥ 2     | Se informa, sin criterio de compuerta                |

**Naturaleza de la evidencia.** El ajuste es exploratorio. El veredicto lo da solo la compuerta con registro previo.
SParC *dev* no se usa (queda para S8). Ningún resultado se presenta como eficacia del agente completo (S5): si el módulo
supera la compuerta, entra por igual en Ag\* y en Ag\*+E.

**Dentro del alcance:** el módulo y su registro por turno; su prueba con el modelo simulado; el ajuste de a lo sumo
tres variantes en la muestra de ajuste de SParC *train* ampliada; el registro previo y la compuerta; el análisis de
herencia de la compuerta; la actualización de la tesis (§4.3, iteración 4) al cerrar el sprint.

**Fuera del alcance:** la búsqueda de valores y los ejemplos en la entrada (MVP-5, `007-valores-ejemplos`); la
vinculación explícita y el historial acotado (S5); un reinicio del contexto por cambio de tema; cambios en el estado,
el subesquema, el respaldo o la instrucción de corrección congelados en 004 y 005; un segundo modelo.

## Clarifications

### Session 2026-12-08

- Q: ¿Datos de la compuerta? → A: Diálogos de CoSQL *train* ampliado (unas 100 tablas) no usados en R21, con el
  tamaño que fije la potencia del ajuste; los 900 de R21 motivaron el módulo y no se usan (FR-012).

### Enmiendas tras `speckit-analyze` (2026-12-08, aprobadas por la autora)

- FR-003: excepción de V2 (se conserva el SQL de la misma respuesta; research.md, R4).
- FR-008: EX por posición del turno y latencia por turno (principio III).
- FR-013: la proporción de herencia es la unión (un turno con los dos errores cuenta una vez).
- Casos límite: el SQL anterior con error de ejecución sí se trata; solo el vacío o no analizable queda fuera.

## User Scenarios & Testing *(mandatory)*

La actora es la autora de la tesis, que necesita saber, con el menor gasto posible y sin tocar SParC *dev*, si decidir
explícitamente qué restricciones heredadas siguen mejora la exactitud en los turnos de seguimiento, con y sin estado.

### User Story 1 - Módulo y prueba sin gasto (Priority: P1)

La autora necesita el módulo integrado en Ag y en Ag+E2 como dos configuraciones nuevas, y poder ejecutarlas con el
modelo simulado, con el registro de cada turno que muestre las restricciones heredadas y la decisión sobre cada una.

**Why this priority**: Sin el módulo no hay nada que medir; la prueba simulada comprueba el registro y el coste sin
gastar.

**Independent Test**: Ejecutar las dos configuraciones nuevas con el modelo simulado sobre una muestra pequeña y
comprobar que el registro de cada turno t ≥ 2 lista las restricciones del SQL anterior y una decisión por restricción,
y que el turno 1 no tiene restricciones heredadas.

**Acceptance Scenarios**:

1. **Given** un turno t ≥ 2 cuyo SQL anterior se analiza, **When** se ejecuta una configuración con el módulo,
   **Then** el registro lista cada restricción del SQL anterior con su tipo y la decisión (conservar, quitar o cambiar).
2. **Given** un SQL anterior que el analizador no puede leer, **When** se ejecuta el turno, **Then** el módulo no se
   aplica, el turno sigue el flujo de la configuración sin módulo y el registro lo marca.
3. **Given** las dos configuraciones nuevas, **When** se comparan con Ag y Ag+E2, **Then** la única diferencia es el
   módulo: mismo modelo, estado, subesquema, respaldo e instrucción de corrección.

---

### User Story 2 - Ajuste de la variante (Priority: P2)

La autora necesita elegir, con datos de ajuste y antes del registro previo, la variante del módulo y el tamaño de la
muestra de la compuerta.

**Why this priority**: Fija con datos lo que el registro previo necesita y evita gastar la compuerta en una variante
peor.

**Independent Test**: Ejecutar las variantes en la muestra de ajuste y comprobar que el informe da por variante la EX
en t ≥ 2, la ΔEX frente a la configuración sin módulo con intervalo, los errores de herencia (sobrante y omitida),
*tokens*, llamadas y coste por turno.

**Acceptance Scenarios**:

1. **Given** la muestra de ajuste, **When** se ejecutan las variantes con Ag+E2, **Then** se elige la de mayor EX en
   t ≥ 2; ante un empate dentro de 1 pp, la de menos *tokens* por turno.
2. **Given** la variante elegida, **When** se ejecuta también con Ag, **Then** el informe da la ΔEX de los dos brazos.
3. **Given** el informe, **When** se prepara el registro previo, **Then** el tamaño de la muestra de la compuerta se
   calcula con la variabilidad observada y queda escrita la diferencia mínima detectable.

---

### User Story 3 - Registro previo y compuerta (Priority: P3)

La autora necesita un veredicto sobre el módulo, con criterios fijados en un commit anterior a la primera ejecución
sobre los datos de la compuerta.

**Why this priority**: Es la única evidencia con veredicto del sprint y la que decide si el módulo entra en el agente
completo.

**Independent Test**: Comprobar que el commit del registro previo precede a la primera ejecución de la compuerta y que
el informe nombra cada criterio con su resultado.

**Acceptance Scenarios**:

1. **Given** el registro previo (variante, n, semilla, datos y criterios), **When** se ejecuta la compuerta, **Then**
   se ejecutan las cuatro configuraciones (Ag y Ag+E2, con y sin módulo) sobre los mismos diálogos.
2. **Given** los registros, **When** se calcula el informe, **Then** da la ΔEX en t ≥ 2 con intervalo en cada brazo,
   la proporción de turnos t ≥ 2 con errores de herencia sobrante y omitida con y sin módulo, *tokens* y coste por
   turno, y el resultado de cada criterio.
3. **Given** un criterio que falla, **When** se cierra el informe, **Then** el resultado se reporta como negativo o no
   concluyente, sin segunda ronda ni cambio de criterios.

---

### User Story 4 - Cierre del sprint y documentos vivos (Priority: P4)

La autora necesita la iteración 4 en la sección del producto mínimo de la tesis, el `README.md` y `PLAN_FASES.md` al
día, con cada cifra generada por *script*.

**Why this priority**: Cierra el sprint según las reglas del repositorio.

**Independent Test**: Regenerar las macros del sprint y compilar la tesis sin referencias indefinidas.

**Acceptance Scenarios**:

1. **Given** los informes de US2 y US3, **When** se ejecuta el *script* de cifras del sprint, **Then** se generan las
   macros y la tesis compila.

---

### Edge Cases

- Turno 1: no hay restricciones heredadas; el módulo no se aplica y no añade llamadas.
- SQL anterior vacío: el módulo no se aplica; el registro lo marca. Un SQL anterior que se analiza pero dio error de
  ejecución sí se trata (el historial predicho no distingue la ejecución; enmienda del análisis, 2026-12-08).
- SQL anterior con subconsultas, UNION, INTERSECT o EXCEPT: se enumeran las restricciones del nivel superior y de cada
  rama; si el analizador no puede separarlas, se trata como no analizable.
- Respuesta del modelo que no sigue el formato de la decisión: se registra, el turno sigue sin módulo y cuenta para la
  tasa de fallos del módulo que da el informe.
- Ag+E2 cuando el primer intento pasa al respaldo: el respaldo (Ag sobre el esquema completo) también lleva el módulo,
  para que el brazo con estado no pierda el módulo en sus turnos más difíciles.
- CoSQL: preguntas con el intercambio de aclaración incluido («Do you mean…? | yes»); se tratan como la pregunta del
  turno, sin cambios.

## Requirements *(mandatory)*

### Functional Requirements

**Módulo**

- **FR-001** [Soporte RSL, apoyo parcial + Innovador] El sistema MUST ofrecer un módulo que, en cada turno t ≥ 2,
  enumere sin modelo las restricciones del SQL predicho en el turno anterior (tablas, condiciones del WHERE, agrupación,
  orden y límite, columnas seleccionadas) y obtenga del modelo, con la pregunta actual, una decisión por restricción:
  conservar, quitar o cambiar. *Soporte RSL:* clase «Análisis del discurso, la intención y la correferencia»
  (`latex/slr/tablas/efectos.tex`: mediana 7,3 pp, 4 estudios, 3/1/0, confianza moderada; S1 oportunidad, S2 sí, S3 sí,
  S4 sin datos de era en la tabla: apoyo parcial, compensado por la compuerta). *Innovador:* la decisión por
  restricción sobre una lista obtenida con el analizador del estado.
- **FR-002** [Soporte RSL + Diseño de evaluación] La generación MUST partir del SQL previo y editarlo según la decisión
  de FR-001. *Soporte RSL:* clase «SQL / resultados previos» (`efectos.tex`: mediana 6,7 pp, 8 estudios, 7/1/0,
  confianza alta; S1 oportunidad, S2 sí, S3 sí; S4 sin datos de era en la tabla).  El SQL previo ya está en la entrada de A0
  (003) y de Ag (004), sin instrucción de editarlo.
- **FR-003** [Ingeniería] Si el SQL anterior no se analiza, está vacío o la respuesta del modelo no sigue el formato de
  la decisión, el turno MUST seguir el flujo de la configuración sin módulo y el registro MUST marcarlo. Excepción en
  V2 (FR-006), donde la decisión llega en la misma respuesta que el SQL: se conserva ese SQL, la decisión se marca
  inválida y cuenta como fallo del módulo, sin repetir la generación (research.md, R4; aprobado por la autora,
  2026-12-08).
- **FR-004** [Diseño de evaluación] El registro de cada turno MUST incluir las restricciones enumeradas, la decisión por
  restricción, si el módulo se aplicó y las llamadas, *tokens* y coste que añade.

**Configuraciones**

- **FR-005** [Diseño de evaluación; principio IV] Se MUST definir dos configuraciones nuevas, Ag + módulo y Ag+E2 +
  módulo, idénticas a A-min y A-min-estado-col (congeladas en 004 y 005) salvo el módulo; en Ag+E2 + módulo, el
  respaldo lleva también el módulo.
- **FR-006** [Diseño de evaluación] El ajuste MUST comparar a lo sumo tres variantes del módulo, solo con Ag+E2: (V1)
  decisión en una llamada aparte y edición explícita; (V2) decisión integrada en la instrucción de generación y
  edición explícita; (V3) decisión en una llamada aparte, sin instrucción de edición. Se elige la de mayor EX en t ≥ 2;
  ante un empate dentro de 1 pp, la de menos *tokens* por turno. La variante elegida queda en el registro previo.

**Medidas**

- **FR-007** [Diseño de evaluación] La medida principal MUST ser la ΔEX en t ≥ 2 (con módulo − sin módulo) en cada
  brazo, con intervalo al 95 % por *bootstrap* pareado por diálogo (10 000 réplicas, semilla 2026), como en 005/FR-008.
- **FR-008** [Diseño de evaluación] El informe MUST dar, por configuración, la EX en t ≥ 2, QM, IM, la EX por posición
  del turno (1, 2, 3, 4, ≥ 5; principio III), *tokens* de entrada y salida, llamadas, latencia y coste por turno, la tasa de aplicación y de fallo del módulo, y la proporción de turnos t ≥ 2 con
  errores de herencia sobrante (regla de R22, `resultados/exploracion/r21/sobreherencia.py`) y omitida (regla de
  `diseno.py`).
- **FR-009** [Diseño de evaluación] El informe MUST dar también la razón de *tokens* de entrada por turno entre Ag+E2 +
  módulo y Ag + módulo, para comprobar, de forma descriptiva, que el módulo no anula el ahorro del estado medido en 005.

**Protocolo**

- **FR-010** [Diseño de evaluación] El ajuste MUST hacerse sobre la muestra de ajuste de S3
  (`s2_tuning_s2026_n225.json`) con el esquema ampliado de unas 100 tablas (005), sin veredicto.
- **FR-011** [Diseño de evaluación] El registro previo MUST fijar, en un commit anterior a la primera ejecución de la
  compuerta, la variante, los datos, el tamaño de la muestra, la semilla y los criterios de FR-013.
- **FR-012** [Diseño de evaluación] La compuerta MUST ejecutarse sobre diálogos elegibles de CoSQL *train* ampliado
  (unas 100 tablas por base) no usados en R21 (`r21_cosql_s2026_n900.json`), con el tamaño que fije la potencia del
  ajuste y la semilla 2026; los diálogos de R21, cuyos errores motivaron el módulo, y SParC *dev* no se usan
  (decisión de la autora, 2026-12-08). Las cuatro configuraciones se ejecutan sobre esos mismos diálogos.
- **FR-013** [Diseño de evaluación] El módulo MUST superar la compuerta solo si, en Ag+E2, el límite inferior del
  intervalo de la ΔEX en t ≥ 2 es mayor que 0 y la proporción de turnos t ≥ 2 con EX = 0 y al menos un error de
  herencia (sobrante u omitida; un turno con los dos cuenta una vez) es menor con módulo que sin él. El resultado de Ag se informa sin criterio. El resultado se reporta sea cual
  sea, sin segunda ronda.

**Gasto y reproducibilidad**

- **FR-014** [Restricción] Cada ejecución con modelo real MUST tener una estimación previa del arnés y un límite en USD
  fijado por la autora; la ejecución se detiene al alcanzarlo (005/FR-017).
- **FR-015** [Restricción] De CoSQL solo se versionan cifras agregadas (005/FR-016, R21). Toda cifra de la tesis MUST
  salir de un *script* de cifras del sprint; repetir el análisis desde los registros MUST dar el mismo informe.

### Key Entities

- **Restricción heredada:** elemento del SQL del turno anterior (tabla, condición, agrupación, orden, límite o columna)
  con su tipo y su texto normalizado.
- **Decisión del módulo:** por restricción, conservar, quitar o cambiar, con la respuesta del modelo y su validez.
- **Variante del módulo:** V1, V2 o V3 de FR-006, con su instrucción y sus llamadas por turno.
- **Informe de ajuste:** métricas por variante y brazo, ΔEX con intervalo y errores de herencia.
- **Registro previo e informe de la compuerta:** criterios de FR-011 y FR-013 y su resultado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** En la prueba simulada, el 100 % de los turnos t ≥ 2 con SQL anterior analizable registra sus restricciones
  y una decisión por restricción, y ningún turno 1 añade llamadas.
- **SC-002** Las configuraciones con módulo difieren de A-min y A-min-estado-col solo en el módulo (mismas huellas de
  *prompts*, parámetros del estado y respaldo, salvo la instrucción del módulo).
- **SC-003** El informe de ajuste contiene, por variante, las medidas de FR-008 y la ΔEX con intervalo.
- **SC-004** El registro previo está en un commit anterior a la primera ejecución de la compuerta, y el informe de la
  compuerta nombra cada criterio con su resultado.
- **SC-005** El gasto real de cada ejecución no supera el límite fijado por la autora.
- **SC-006** Lo versionado de CoSQL contiene solo agregados.
- **SC-007** La iteración 4 de la tesis compila sin cifras escritas a mano y sin referencias indefinidas.

## Assumptions

- El analizador SQL del estado lee la gran mayoría de los SQL predichos; los que no lee siguen el flujo sin
  módulo (FR-003), y su número se informa.
- El módulo añade como mucho una llamada por turno t ≥ 2 en V1 y V3, y ninguna en V2; con *tokens* de entrada del orden
  del SQL anterior y la pregunta, su coste es pequeño frente al de la generación con el esquema. La estimación del
  arnés da la cifra antes de cada ejecución.
- Con decodificación determinista, cada configuración se ejecuta una vez (como en 004 y 005).
- Las reglas de herencia sobrante y omitida son heurísticas; la sobrante no ve las condiciones heredadas dentro de
  subconsultas. Se usan igual con y sin módulo, de modo que su sesgo no favorece a ninguno.
- La muestra de ajuste es de SParC y la compuerta, de CoSQL; ambos comparten bases, de modo que la compuerta mide
  diálogos nuevos, no bases nuevas (limitación ya declarada en 005).

## Trazabilidad con 004, 005 y el análisis de diseño

| Elemento de este sprint             | Origen                                         | Relación                                                  |
|-------------------------------------|------------------------------------------------|-----------------------------------------------------------|
| Ag y Ag+E2                          | 004 y 005, congeladas                          | Brazos sin módulo; solo se añade el módulo                |
| Analizador SQL del estado           | 003 (estado)                                   | Enumera las restricciones heredadas sin modelo            |
| Reglas de herencia                  | R22 (`r21/sobreherencia.py`) y `diseno.py`     | Medida del mecanismo en el ajuste y la compuerta          |
| Cotas del módulo                    | `resultados/exploracion/diseno/diseno.json`    | Motivo de la iteración (criterio de refinamiento, §4.3.1) |
| Muestra de ajuste y bases ampliadas | 003 (`s2_tuning_s2026_n225.json`) y 005 (n100) | Se reutilizan sin cambios                                 |
| Datos de la compuerta               | CoSQL *train* ampliado, sin los diálogos de R21 | Independientes del análisis que motivó el módulo (FR-012) |
