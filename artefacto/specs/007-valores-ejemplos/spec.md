# Feature Specification: Ejemplos en la entrada y búsqueda de valores

**Feature Branch**: `007-valores-ejemplos` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-12-09

**Status**: Aprobada por la autora (2026-12-09), con Q1 y Q2 resueltas; lista para `speckit-plan`

**Input**: Sprint S4c (iteración 5 del producto mínimo, MVP-5), con el alcance que aprobó la autora el 2026-12-09:
los ejemplos en la entrada son el componente con compuerta y la búsqueda de valores, un complemento sin compuerta
propia. El análisis de diseño (`resultados/exploracion/diseno/`, tesis §4.3.6) asignó los dos componentes a esta
iteración con el criterio de refinamiento de la tesis (§4.3.1).

**Convenciones.** Cada requisito lleva su tipo según el principio II de la constitución (3.1.0) e indica, cuando
procede, el requisito de 005 o 006 del que es análogo («006/FR-0xx»). Las cifras citadas proceden de los informes
versionados en `resultados/`; ninguna sustituye a las que produzcan los *scripts* del sprint.

## Contexto y alcance

**Qué problema ataca.** En el gate R21 (CoSQL *train*, unas 100 tablas por base), dos tipos de error de Ag+E2
(A-min-estado-col) en los turnos t ≥ 2 tienen cotas distintas (`diseno.json`, `cotas_ag_e2_r21`):

- **Selección** (columnas o expresiones del SELECT distintas de la referencia): la cota de mejora de la EX en t ≥ 2
  más alta entre los componentes sin probar (`cota_pp.seleccion`).
- **Valores** (la consulta coincide con la referencia salvo en los literales): cota menor que el margen de 2 pp
  (`cota_pp.valores`), y parte de ella solo por mayúsculas (`cota_pp.valores_mayusculas`).

La compuerta con todos los diálogos de CoSQL no usados en R21 detecta solo una diferencia mayor que el margen
(`resultados/restricciones/ajuste/potencia.json`). Por eso la búsqueda de valores no puede superar una compuerta por
sí sola, y los ejemplos son el componente con compuerta.

**Qué se prueba.** Antes de generar, la entrada de la generación recibe k ejemplos resueltos (pregunta y SQL) de
diálogos de SParC *train* de otras bases, elegidos por su parecido con la pregunta actual. Cuando la pregunta es de
seguimiento, cada ejemplo incluye también el turno anterior de su diálogo. El componente añade ejemplos, no
instrucciones: en la iteración 4 (S4b, negativa), las instrucciones explícitas empeoraron la EX
(`resultados/restricciones/ajuste/decision.md`). Como complemento, una búsqueda de valores sin modelo corrige los
literales del SQL predicho que no existen en la columna y sí existen con otra escritura (mayúsculas, espacios).

| Contraste                                 | Medida principal | Condición                                                    |
|-------------------------------------------|------------------|--------------------------------------------------------------|
| (Ag+E2 + ejemplos) frente a Ag+E2         | ΔEX en t ≥ 2     | Límite inferior del IC 95 % > 0 y menos errores de selección |
| (Ag + ejemplos) frente a Ag               | ΔEX en t ≥ 2     | Se informa, sin criterio de compuerta                        |

**Naturaleza de la evidencia.** El ajuste es exploratorio. El veredicto lo da solo la compuerta con registro previo.
SParC *dev* no se usa (queda para S8). Si los ejemplos superan la compuerta, entran por igual en Ag\* y en Ag\*+E (S5).

**Dentro del alcance:** el banco de ejemplos y su recuperación; la búsqueda de valores; las configuraciones nuevas y su
prueba con el modelo simulado; el ajuste de a lo sumo tres variantes de los ejemplos y la medida de la búsqueda de
valores; el registro previo y la compuerta, si el ajuste lo justifica; la tesis (§4.3, iteración 5) al cerrar.

**Fuera del alcance:** la vinculación explícita, el historial acotado y las herramientas del agente (S5); el módulo de
restricciones de 006 (cerrado como negativo); ejemplos de CoSQL o de SParC *dev*; cambios en el estado, el subesquema,
el respaldo o la instrucción de corrección congelados en 004 y 005; un segundo modelo; ejemplos escritos a mano.

## Clarifications

### Session 2026-12-09

- Alcance (decisión de la autora): ejemplos con compuerta; búsqueda de valores como complemento medido en el ajuste.
- Q1: ¿Cómo se mide la búsqueda de valores? → A: Una ejecución de ajuste aparte: la variante elegida con la búsqueda
  activa frente a la misma sin ella (FR-006).
- Q2: ¿Parecido y variantes? → A: Parecido por vectores de la pregunta (la fuente de vectores ya usada); V1 k = 3
  con la pregunta; V2 k = 6 con la pregunta; V3 k = 3 con la pregunta y la pregunta anterior (FR-003, FR-008).

### Enmiendas tras `speckit-analyze` (2026-12-09, aprobadas por la autora)

- FR-001: se declara qué parte es Innovador y qué parte Ingeniería (principio II).
- FR-005: veredicto S1–S4 del soporte de la búsqueda de valores y qué compensa el S1 (principio II).
- FR-017: el componente de la compuerta son los ejemplos más la búsqueda de valores si entra en el ajuste; el efecto
  propio de la búsqueda de valores solo se informa como resultado exploratorio del ajuste (principio IV).
- FR-019: del banco solo se versiona su huella.

## User Scenarios & Testing *(mandatory)*

La actora es la autora de la tesis, que necesita saber, con el menor gasto posible y sin tocar SParC *dev*, si los
ejemplos resueltos en la entrada mejoran la exactitud en los turnos de seguimiento, con y sin estado.

### User Story 1 - Banco, componentes y prueba sin gasto (Priority: P1)

La autora necesita el banco de ejemplos, la búsqueda de valores y las configuraciones nuevas, y poder ejecutarlas con
el modelo simulado, con el registro de cada turno que muestre los ejemplos elegidos y los literales corregidos.

**Why this priority**: Sin el banco ni las configuraciones no hay nada que medir; la prueba simulada comprueba el
registro, la exclusión de bases y el coste sin gastar.

**Independent Test**: Ejecutar las configuraciones nuevas con el modelo simulado sobre una muestra pequeña y comprobar
que cada turno registra k ejemplos de bases distintas de la suya, ninguno de la muestra de ajuste, y los literales que
la búsqueda de valores cambió.

**Acceptance Scenarios**:

1. **Given** un turno de la base B, **When** se recuperan los ejemplos, **Then** ninguno es de la base B ni de un
   diálogo de la muestra de ajuste, y el registro lista sus identificadores y su parecido.
2. **Given** un turno t ≥ 2, **When** se recuperan los ejemplos, **Then** cada ejemplo incluye el turno anterior de su
   diálogo; en un turno 1, los ejemplos son primeros turnos o turnos sueltos sin contexto.
3. **Given** un SQL predicho con un literal que no está en la columna y sí está con otra escritura, **When** se aplica
   la búsqueda de valores, **Then** se sustituye por el valor real antes de ejecutar y el registro guarda el cambio.
4. **Given** las configuraciones nuevas, **When** se comparan con Ag y Ag+E2, **Then** la única diferencia es el
   componente: mismo modelo, estado, subesquema, respaldo e instrucción de corrección.

---

### User Story 2 - Ajuste (Priority: P2)

La autora necesita elegir, con datos de ajuste y antes del registro previo, la variante de los ejemplos, si la
búsqueda de valores entra, y el tamaño de la muestra de la compuerta, o cerrar la iteración si nada mejora.

**Why this priority**: Fija con datos lo que el registro previo necesita y evita gastar la compuerta en un componente
que el ajuste ya muestra sin efecto.

**Independent Test**: Ejecutar las variantes en la muestra de ajuste y comprobar que el informe da por variante la EX
en t ≥ 2, la ΔEX frente a la configuración sin componente con intervalo, los errores de selección y de valores,
*tokens*, llamadas, latencia y coste por turno.

**Acceptance Scenarios**:

1. **Given** la muestra de ajuste, **When** se ejecutan las variantes con Ag+E2, **Then** se elige la de mayor EX en
   t ≥ 2; ante un empate dentro de 1 pp, la de menos *tokens* por turno.
2. **Given** la variante elegida, **When** se mide la búsqueda de valores, **Then** entra solo si su ΔEX en t ≥ 2 frente
   a la variante sin ella es ≥ 0.
3. **Given** que ninguna variante mejora Ag+E2 (ΔEX ≤ 0), **When** se cierra el ajuste, **Then** la autora decide entre
   la compuerta y el cierre negativo sin compuerta (regla de 006, research.md R8).

---

### User Story 3 - Registro previo y compuerta (Priority: P3)

La autora necesita un veredicto sobre los ejemplos, con criterios fijados en un commit anterior a la primera ejecución
sobre los datos de la compuerta.

**Why this priority**: Es la única evidencia con veredicto del sprint y la que decide si los ejemplos entran en el
agente completo.

**Independent Test**: Comprobar que el commit del registro previo precede a la primera ejecución de la compuerta y que
el informe nombra cada criterio con su resultado.

**Acceptance Scenarios**:

1. **Given** el registro previo (variante, búsqueda de valores sí o no, n, semilla, datos y criterios), **When** se
   ejecuta la compuerta, **Then** se ejecutan las cuatro configuraciones (Ag y Ag+E2, con y sin componente) sobre los
   mismos diálogos.
2. **Given** los registros, **When** se calcula el informe, **Then** da la ΔEX en t ≥ 2 con intervalo en cada brazo, la
   proporción de turnos t ≥ 2 con errores de selección y de valores con y sin componente, *tokens* y coste por turno,
   y el resultado de cada criterio.
3. **Given** un criterio que falla, **When** se cierra el informe, **Then** el resultado se reporta como negativo o no
   concluyente, sin segunda ronda ni cambio de criterios.

---

### User Story 4 - Cierre del sprint y documentos vivos (Priority: P4)

La autora necesita la iteración 5 en la sección del producto mínimo de la tesis, el `README.md` y `PLAN_FASES.md` al
día, con cada cifra generada por *script*.

**Why this priority**: Cierra el sprint según las reglas del repositorio.

**Independent Test**: Regenerar las macros del sprint y compilar la tesis sin referencias indefinidas.

**Acceptance Scenarios**:

1. **Given** los informes de US2 y, si se ejecuta, de US3, **When** se ejecuta el *script* de cifras del sprint,
   **Then** se generan las macros y la tesis compila.

---

### Edge Cases

- Turno 1: los ejemplos se recuperan igual, sin turno anterior; la búsqueda de valores también se aplica.
- Banco sin k candidatos válidos tras las exclusiones: se usan los que haya y el registro lo marca.
- Pregunta de CoSQL con el intercambio de aclaración incluido («Do you mean…? | yes»): se usa como la pregunta del
  turno para recuperar ejemplos, sin cambios.
- Literal que coincide con varios valores reales (p. ej., distintos solo en mayúsculas): no se cambia y el registro lo
  marca como ambiguo.
- Literal numérico, fecha o patrón con comodines (LIKE): la búsqueda de valores no lo toca.
- SQL predicho que no se analiza: la búsqueda de valores no se aplica y se ejecuta tal cual.
- Ag+E2 cuando el primer intento pasa al respaldo: el respaldo lleva también los ejemplos y la búsqueda de valores
  (como en 006).
- La búsqueda de valores lee valores de las bases de la evaluación: es un acceso sin modelo al contenido que el sistema
  ya consulta al ejecutar; no expone la referencia.

## Requirements *(mandatory)*

### Functional Requirements

**Banco y recuperación de ejemplos**

- **FR-001** [Innovador (ejemplos de diálogo) + Ingeniería (banco y recuperación)] El sistema MUST ofrecer un banco de ejemplos (pregunta, SQL de referencia y, si
  existe, el turno anterior del diálogo) construido solo con SParC *train*, sin los diálogos de la muestra de ajuste
  (`s2_tuning_s2026_n225.json`). *Innovador:* ejemplos de diálogo con su turno anterior en un agente con estado; la
  revisión no tiene una clase propia para los ejemplos en la entrada (tesis, `tab:mvp-diseno`).
- **FR-002** [Diseño de evaluación] La recuperación MUST excluir los ejemplos de la base del turno, como ocurre en
  SParC *dev*, cuyas bases no están en *train*; así ningún ejemplo comparte base con la pregunta.
- **FR-003** [Ingeniería] Para cada turno, la recuperación MUST elegir los k ejemplos más parecidos a la pregunta
  actual, por similitud de vectores de la pregunta (en V3, de la pregunta y la pregunta anterior; FR-008). En los turnos t ≥ 2, cada
  ejemplo MUST incluir el turno anterior de su diálogo.
- **FR-004** [Ingeniería] Los ejemplos MUST entrar en la entrada de la generación como pares pregunta–SQL, sin texto
  de instrucción nuevo salvo una línea de encabezado fija.

**Búsqueda de valores**

- **FR-005** [Soporte RSL, apoyo parcial] El sistema MUST ofrecer una búsqueda de valores sin modelo que, antes de
  ejecutar, compare cada literal de texto del SQL predicho con los valores reales de su columna y lo sustituya cuando
  no exista tal cual y exista un único valor igual sin distinguir mayúsculas ni espacios en los extremos. *Soporte RSL:*
  clase «Enriquecimiento del esquema y del contenido» (`latex/slr/tablas/efectos.tex`: mediana 2,5 pp, 11 estudios,
  11/0/0, confianza alta; lectura del brazo multiturno «efecto modesto», mediana 2,53 pp,
  `\ganMtPItresEnriquecimientoEsquemaLect` en `latex/slr/numeros.tex`). Veredicto: S1 no (lectura «efecto modesto»),
  S2 sí (confianza alta), S3 sí (11 estudios), S4 sin datos de era en la tabla: apoyo parcial, compensado por su
  medida aislada en el ajuste (FR-006). Su cota en esta iteración es menor que el margen, de ahí que no tenga
  compuerta propia.
- **FR-006** [Diseño de evaluación] La búsqueda de valores MUST medirse en el ajuste con una ejecución aparte: la variante
  elegida con la búsqueda activa frente a la misma sin ella (Q1), y entrar en la
  compuerta solo si no perjudica (ΔEX en t ≥ 2 ≥ 0 frente a la variante sin ella).

**Configuraciones**

- **FR-007** [Diseño de evaluación; principio IV] Se MUST definir configuraciones nuevas, Ag + componente y Ag+E2 +
  componente, idénticas a A-min y A-min-estado-col (congeladas en 004 y 005) salvo el componente; en Ag+E2 +
  componente, el respaldo lleva también el componente (006/FR-005).
- **FR-008** [Diseño de evaluación] El ajuste MUST comparar a lo sumo tres variantes de los ejemplos, solo con Ag+E2:
  (V1) k = 3 por la pregunta; (V2) k = 6 por la pregunta; (V3) k = 3 por la pregunta y la pregunta anterior (Q2). Se elige la de mayor EX en t ≥ 2; ante un empate dentro de 1 pp, la de menos *tokens*
  por turno (006/FR-006).
- **FR-009** [Diseño de evaluación] El registro de cada turno MUST incluir los identificadores de los ejemplos, su
  parecido y su base, los literales cambiados por la búsqueda de valores (o el motivo de no cambiarlos) y las llamadas,
  *tokens* y coste que añade el componente.

**Medidas**

- **FR-010** [Diseño de evaluación] La medida principal MUST ser la ΔEX en t ≥ 2 (con componente − sin componente) en
  cada brazo, con intervalo al 95 % por *bootstrap* pareado por diálogo (10 000 réplicas, semilla 2026), como en
  006/FR-007.
- **FR-011** [Diseño de evaluación] El informe MUST dar, por configuración, la EX en t ≥ 2, QM, IM, la EX por posición
  del turno (1, 2, 3, 4, ≥ 5; principio III), *tokens* de entrada y salida, llamadas, latencia y coste por turno, la
  proporción de turnos t ≥ 2 con errores de selección (categoría de `resultados/exploracion/fallos/fallos.py`) y de valores
  (regla de `resultados/exploracion/diseno/diseno.py`), y el número de literales cambiados por la búsqueda de valores.
- **FR-012** [Diseño de evaluación] El informe MUST dar también la razón de *tokens* de entrada por turno entre Ag+E2 +
  componente y Ag + componente, para comprobar, de forma descriptiva, que los ejemplos no anulan el ahorro del estado
  medido en 005 (006/FR-009).

**Protocolo**

- **FR-013** [Diseño de evaluación] El ajuste MUST hacerse sobre la muestra de ajuste de S3 (`s2_tuning_s2026_n225.json`)
  con el esquema ampliado de unas 100 tablas (005), reutilizando las ejecuciones sin componente de 005, sin veredicto.
- **FR-014** [Diseño de evaluación] Si ninguna variante mejora Ag+E2 en el ajuste (ΔEX ≤ 0), la autora MUST decidir
  entre la compuerta y el cierre negativo sin compuerta, como en 006 (research.md, R8).
- **FR-015** [Diseño de evaluación] El registro previo MUST fijar, en un commit anterior a la primera ejecución de la
  compuerta, la variante, si entra la búsqueda de valores, los datos, el tamaño de la muestra, la semilla y los
  criterios de FR-017.
- **FR-016** [Diseño de evaluación] La compuerta MUST ejecutarse sobre diálogos elegibles de CoSQL *train* ampliado no
  usados en R21 (`r21_cosql_s2026_n900.json`), con el tamaño que fije la potencia del ajuste y la semilla 2026; los
  diálogos de R21 y SParC *dev* no se usan (006/FR-012). Las cuatro configuraciones se ejecutan sobre esos mismos
  diálogos, y los ejemplos siguen saliendo del banco de SParC *train* de otras bases.
- **FR-017** [Diseño de evaluación] El componente de la compuerta son los ejemplos y, si entró en el ajuste (FR-006), la
  búsqueda de valores; el registro previo lo fija y la tesis informa el veredicto para ese conjunto, sin atribuirlo
  solo a los ejemplos. El componente MUST superar la compuerta solo si, en Ag+E2, el límite inferior del
  intervalo de la ΔEX en t ≥ 2 es mayor que 0 y la proporción de turnos t ≥ 2 con EX = 0 y error de selección es menor
  con componente que sin él. El resultado de Ag se informa sin criterio. El resultado se reporta sea cual sea, sin
  segunda ronda.

**Gasto y reproducibilidad**

- **FR-018** [Restricción] Cada ejecución con modelo real MUST tener una estimación previa del arnés y un límite en USD
  fijado por la autora; la ejecución se detiene al alcanzarlo (006/FR-014).
- **FR-019** [Restricción] De CoSQL solo se versionan cifras agregadas; del banco (SParC *train*) solo se versiona su
  huella (`bank_sha256`). Toda cifra de la tesis MUST salir de un *script* de cifras del sprint;
  repetir el análisis desde los registros MUST dar el mismo informe (006/FR-015).

### Key Entities

- **Ejemplo del banco:** diálogo y turno de SParC *train*, base, pregunta, SQL de referencia y turno anterior si existe.
- **Recuperación:** por turno, los k ejemplos elegidos con su parecido y las exclusiones aplicadas.
- **Corrección de valor:** literal original, columna, valor sustituido o motivo de no sustituir.
- **Variante:** k y forma de recuperación (FR-008), con la búsqueda de valores sí o no.
- **Informe de ajuste:** métricas por variante y brazo, ΔEX con intervalo, errores de selección y de valores.
- **Registro previo e informe de la compuerta:** criterios de FR-015 y FR-017 y su resultado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001** En la prueba simulada, el 100 % de los turnos registra sus ejemplos, ninguno de la base del turno ni de la
  muestra de ajuste, y en los turnos t ≥ 2 cada ejemplo trae su turno anterior.
- **SC-002** Las configuraciones con componente difieren de A-min y A-min-estado-col solo en el componente (mismas
  huellas de *prompts*, parámetros del estado y respaldo, salvo el bloque de ejemplos).
- **SC-003** El informe de ajuste contiene, por variante, las medidas de FR-011 y la ΔEX con intervalo, y la medida de
  la búsqueda de valores.
- **SC-004** Si se ejecuta la compuerta, el registro previo está en un commit anterior a su primera ejecución y el
  informe nombra cada criterio con su resultado.
- **SC-005** El gasto real de cada ejecución no supera el límite fijado por la autora.
- **SC-006** Lo versionado de CoSQL contiene solo agregados.
- **SC-007** La iteración 5 de la tesis compila sin cifras escritas a mano y sin referencias indefinidas.

## Assumptions

- Los ejemplos no añaden llamadas al modelo de generación; añaden *tokens* de entrada del orden de k preguntas y SQL,
  pequeños frente al esquema. Si la recuperación usa vectores, el banco se calcula una vez y su coste se informa.
- Con decodificación determinista, cada configuración se ejecuta una vez (como en 004–006).
- SParC y CoSQL comparten bases; al excluir la base del turno, ningún ejemplo del banco comparte base con un diálogo de
  la compuerta, de modo que no hay fuga entre ambos.
- La regla de errores de valores y la categoría de selección son heurísticas; se usan igual con y sin componente.
- La muestra de ajuste es de SParC y la compuerta, de CoSQL (limitación ya declarada en 005).

## Trazabilidad con 004–006 y el análisis de diseño

| Elemento de este sprint             | Origen                                          | Relación                                                  |
|-------------------------------------|-------------------------------------------------|-----------------------------------------------------------|
| Ag y Ag+E2                          | 004 y 005, congeladas                           | Brazos sin componente; solo se añade el componente        |
| Cotas de selección y valores        | `resultados/exploracion/diseno/diseno.json`     | Motivo de la iteración (criterio de refinamiento, §4.3.1) |
| Lección de instrucciones explícitas | 006, `resultados/restricciones/ajuste/`         | Ejemplos en lugar de instrucciones                        |
| Potencia de la compuerta            | 006, `potencia.json`                            | La búsqueda de valores no tiene compuerta propia          |
| Regla de cierre sin compuerta       | 006, research.md R8                             | Misma regla si el ajuste no mejora Ag+E2 (FR-014)         |
| Muestra de ajuste y bases ampliadas | 003 (`s2_tuning_s2026_n225.json`) y 005 (n100)  | Se reutilizan sin cambios                                 |
| Datos de la compuerta               | CoSQL *train* ampliado, sin los diálogos de R21 | Independientes del análisis que motivó la iteración       |
