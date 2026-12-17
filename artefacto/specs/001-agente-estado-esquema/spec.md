# Feature Specification: Agente conversacional de *text-to-SQL* con estado del esquema

**Feature Branch**: `001-agente-estado-esquema` (sin rama git: carpeta de especificación; constitución, «Sin ramas por *feature*»)

**Created**: 2026-10-21

**Status**: Aprobada para R6 (Fase 14 v2, R5 cerrado: decisiones D1–D11, E1–E6, O2, F1–F3 y P1 de la autora aplicadas; E7 pendiente)

**Enmienda 2026-12-02** (constitución 3.0.0, replanificación de S4–S8 aprobada por la autora; prevalece sobre el resto
del documento, que se conserva como registro): (1) B1 y B2 dejan de ser configuraciones; la comparación final es P, R,
A y C, y las referencias a B1 y B2 en requisitos, hipótesis y anexos se leen como históricas; (2) H1c se retira; H1 pasa
a medir el estado en esquemas ampliados con tablas de distracción, con los *tokens* de entrada por turno como medida
principal y la EX en t ≥ 2 no inferior (margen de 2 pp, reducción mínima del 30 %, nivel de unas 100 tablas), y HR
compara C con R en EX en t ≥ 2 con el esquema original (`latex/tesis/capitulos/02-planteamiento.tex`); (3) la
evaluación final usa SParC *dev* original y ampliado, y EHR-SeqSQL solo como conjunto exploratorio
(`specs/005-esquemas-grandes/spec.md`); (4) BIRD-Interact queda fuera (datos de referencia solo bajo solicitud).

**Input**: `tesis/00-justificacion/especificacion_propuesta_v2.md` (borrador R2, 2026-10-21): agente conversacional de
*text-to-SQL* multiturno, sin entrenamiento, que mantiene un estado explícito del esquema entre turnos (propuesta K2.2
construida como K2.4), especificado por pilar y con criterio de suficiencia S1–S4 frente a la RSL.

**Convenciones.** Rutas relativas a la raíz del repositorio (la carpeta que contiene `artefacto/`). Cada requisito lleva
su tipo según el principio II de la constitución (2.0.0): **[Soporte RSL]** (con estudio o clase, cifra, fuente y
veredicto: S1–S4 si procede de una clase con efecto; la base de la brecha o el indicador si procede de una brecha),
**[Innovador]** (con su prueba en la comparación), **[Ingeniería]**, **[Decisión]** (D-A1–D-A3) o **[Diseño de
evaluación]**; los tipos mixtos declaran qué parte corresponde a cada uno. Las cifras de las clases proceden de
`tesis/00-justificacion/datos/v2/clases_v2.csv` (brazo multiturno, 72 estudios; corte de efecto 2,62 pp en
`datos/v2/mapa_evidencia_v2.json`); las brechas, de `datos/v2/brechas_v2.csv`; los indicadores de evaluación, de
`v1/datos/mapa_direcciones_indicadores.csv` (brazo multiturno, 72 estudios); los agentes, de `datos/v2/premisas_v2.json`;
la selección de R y la composición de A, de `datos/v2/evidencia_niveles.json`; los análisis con datos de SParC, de
`datos/v2/paso4/analisis_benchmarks.json` (`informe_paso4.md`). Todas se comprueban con
`analysis/src/tesis/verificar_spec.py`. Criterio de suficiencia: **S1** lectura «consenso» u «oportunidad» (efecto
≥ 2,62 pp); **S2** confianza alta o moderada; **S3** al menos 3 estudios con efecto; **S4** dirección positiva en la era
LLM, si hay datos de era.

**Anexos.** [Anexo 1 — Modelo conceptual](anexos/modelo_conceptual.md): diagramas de A, B1, B2 y C, con entradas,
salidas y origen de cada paso. [Anexo 2 — Trazabilidad](anexos/trazabilidad.md): matriz por requisito, fuentes de cada
configuración con página, diferenciación con Rose-SQL, selección de R y composición de A. [Anexo 3 — Ejemplo
trabajado](anexos/ejemplo_trabajado.md): un diálogo con el estado y lo que recibe cada configuración.
Verificación de afirmaciones y su ampliación
R4. Decisiones de la iteración 1: decisiones_iter1.md y
decisiones_paso4.md.

## Contexto de investigación

**Problema, sustentado en la RSL** (brazo multiturno, 72 estudios):

| Aspecto del problema | Evidencia de la RSL |
|---|---|
| Los agentes LLM pierden el contexto heredado entre turnos | R00370 (Lee2025Conversation, p. 9): entre los fallos inconsistentes domina «SQL Generation Issues» (75,0 %), en los que el agente omite restricciones de turnos anteriores; los autores proponen una «explicit query state representation» como trabajo futuro |
| Fallan al vincular valores de la base | R00370 (p. 9): «Value Linking Errors» son la mayor categoría de fallos consistentes (51,9 %) |
| El estado del esquema solo existe con entrenamiento | ISTSQL, STAR y Track-SQL lo entrenan; no se encontró una versión sin entrenamiento (`tesis/00-justificacion/novedad_estado_esquema.md`); el trabajo sin entrenamiento es minoritario en multiturno (21 de 72 estudios, brecha «Trabajo sin entrenamiento en multiturno») |
| El contexto encarece cada turno | El coste de contexto crece con los turnos en 36 de 72 estudios (50,0 %); ningún coste reportado en 45 de 72 (62,5 %) |
| La evaluación de la era LLM es poco comparable | Historial predicho en 33 de 72; resultados por turno en 14 de 72 (19,4 %); métricas por interacción en 11 de 36 estudios de la era LLM frente a 25 de 36 pre-LLM |
| El paradigma de agentes no se ha evaluado sin entrenamiento en los *benchmarks* clásicos | 11 estudios multiturno de agentes; ninguno sin entrenamiento en SParC o CoSQL (`datos/v2/premisas_v2.json`) |

**Pregunta general** (opción A, elegida por la autora en R6, 2026-10-21). ¿En qué medida un estado explícito del
esquema, actualizado con reglas deterministas y usado en la vinculación y en la edición, mejora la exactitud por
interacción de un agente de *text-to-SQL* multiturno sin entrenamiento evaluado con historial predicho?

**Preguntas específicas** (una por nivel de aporte):

| ID | Pregunta | Nivel | Se responde con |
|---|---|---|---|
| PE1 | ¿Supera la composición del agente sin estado a la reimplementación controlada del referente publicado (CoE-SQL), con el mismo modelo e historial predicho? | 1 | HR |
| PE2 | ¿Mejora el estado explícito del esquema la exactitud frente al mismo agente sin estado, y qué parte de la mejora se debe a restringir la edición y a la memoria de varios turnos? | 2 | H1, H1c (confirmatorias); H1b, H3, E1 (exploratorias) |
| PE3 | ¿Qué condiciones de evaluación (historial predicho, métricas por turno y por interacción, coste y registro) hacen comparables y reproducibles los resultados de sistemas sin entrenamiento de la era LLM? | 3 | SC-001 a SC-004b; criterios que pueden fallar: SC-010 (tolerancia de R) y SC-011 (cobertura del analizador SQL) |

**Aportes** (tres niveles, cada uno con su prueba):

| Nivel | Aporte | Tipo | Prueba |
|---|---|---|---|
| 1. Artefacto | Composición de un agente sin entrenamiento con prácticas sustentadas por la RSL (configuración A) | Innovador como composición; sus componentes son de soporte | HR: A frente a R |
| 2. Componente | Estado explícito del esquema usado en la vinculación y en la edición (configuración C); su memoria de varios turnos es un rasgo del diseño que se analiza de forma exploratoria, sin afirmar su eficacia (decisión F2) | Innovador (adaptación de una idea entrenada) | H1, H1c; exploratorias H1b, H3, E1 |
| 3. Evaluación | Arnés multiturno reproducible: historial predicho, métricas por turno y por interacción, coste y registro | Soporte RSL (brechas) | SC-001 a SC-004b, SC-010, SC-011 |

**Hipótesis confirmatorias** (en SParC dev, con historial predicho; métrica principal IM; dos familias independientes,
cada una con α = 0,05; regla de decisión en FR-019; decisiones F1 y F3):

| ID | Familia y orden | Enunciado | Operacionalización | Criterio |
|---|---|---|---|---|
| H1 | Nivel 2, 1.ª | El estado del esquema mejora la exactitud por interacción frente a la base | IM de C frente a A | SC-005 |
| H1c | Nivel 2, 2.ª (solo si H1 muestra efecto) | Restringir la edición al subesquema aporta sobre usar el estado solo en la vinculación | IM de C frente a B2 | SC-005c |
| HR | Nivel 1, única | La composición A mejora la reimplementación controlada del referente | IM de A frente a R | SC-009 |

**Análisis exploratorios** (no confirmatorios; decisiones D3, E1 y E3; FR-025):

| ID | Qué se analiza | Por qué es exploratorio | Criterio |
|---|---|---|---|
| H1b | IM de B2 frente a B1 (memoria de varios turnos) y, en el piloto, con qué frecuencia el agente omite elementos que el estado conserva | En SParC dev, con historial perfecto, lo que falta en t-1 pero estaba en t-2 o t-3 aparece en pocos turnos de seguimiento (columnas 2,4 %, valores 1,2 %, tablas 1,2 %, con θ = 3) | SC-005b (exploratoria) |
| H3 | *Tokens* por turno de C frente a A | El esquema serializado de SParC es pequeño (mediana de 66 *tokens* por turno): la restricción ahorra poco | SC-007 (exploratoria) |
| E1 | Ganancia de C sobre A según el tamaño del esquema (número de tablas) | Solo SParC: rango de tamaños estrecho | SC-006 |

**Alcance de las conclusiones.** Las conclusiones de eficacia se limitan a SParC (20 bases en dev, esquemas pequeños);
la generalización a esquemas grandes o que cambian entre turnos es una hipótesis para trabajo futuro, y E1 no se usa para
sostener validez externa (objeción N05).

**Encuadre metodológico.** Investigación en ciencia del diseño (*Design Science Research*, DSR): el artefacto es una
instancia cuyo diseño se justifica con la RSL configuración por configuración y paso a paso (sección «Justificación de
la propuesta por configuración») y cuya evaluación es un experimento controlado sobre SParC con seis configuraciones
(sección «Modelo conceptual»).

## Antecedentes y trabajos más cercanos

Trabajos de los que la propuesta toma una idea y trabajos más cercanos a sus aportes. «Por qué se elige» indica el
motivo de la elección en la RSL; las páginas de cada afirmación están en el [Anexo 2](anexos/trazabilidad.md), §2.

| Trabajo | Qué hace | Qué se toma | Dónde | Por qué se elige | En qué se diferencia la propuesta |
|---|---|---|---|---|---|
| CoE-SQL (R00072, Zhang2024CoESQL) | Edita el SQL anterior mediante cadenas de ediciones, sin entrenamiento | SQL previo como base de edición; ejemplos con cadenas de edición | A, B1, B2, C (FR-003, FR-021); R | Su técnica es la clase «SQL / resultados previos», que cumple S1–S4; es el único estudio multiturno sin entrenamiento, en SParC, con historial predicho y código completo (Anexo 2, §4) | Se ejecuta como agente, con vinculación explícita y herramientas |
| ACT-SQL (R00086, Zhang2023ACTSQL) | Vinculación paso a paso por *prompting*, sin entrenamiento | El vinculador | FR-007 | Clase «Módulo de vinculación explícita» (consenso); sin entrenamiento, con código y evaluado en SParC | Precedido por recuperación por *embeddings*; en B2 y C, condicionado por el estado |
| Tummalapenta et al. (R00435, Tummalapenta2026Memory) | Compara arquitecturas de memoria conversacional | Una ventana corta de turnos | FR-001 | Aporta, dentro de la clase «Gestión del historial y la memoria» (consenso), la comparación de tamaños de ventana | k se elige en el piloto entre varias ventanas |
| Lee et al. (R00370, Lee2025Conversation) | Analiza los fallos de agentes sin entrenamiento en diálogos sobre historias clínicas | El problema: restricciones perdidas entre turnos y errores de vinculación de valores | Contexto; FR-009 | Es uno de los cinco estudios multiturno de agentes sin entrenamiento (Anexo 2, §5) y publica un análisis de errores por categoría (p. 9) | — (motiva; no se reproduce) |
| BIRD-Interact (R00373, Huo2025BIRDINTERACT) | *Benchmark* interactivo con usuario simulado y dependencia de estado entre subtareas | Una sola oportunidad de depuración por subtarea | FR-011 | Lo usan 3 de los 11 estudios multiturno de agentes | No se usa como *benchmark*: la versión pública no incluye su SQL de referencia (decisión O2; trabajo futuro) |
| SParC (R00126, Yu2019SParC) | *Benchmark* multiturno clásico con QM e IM | *Benchmark* único | FR-020 | Brecha 3: SParC/CoSQL en solo 12 de 36 estudios de la era LLM; permite comparar con la era pre-LLM | — |
| Track-SQL (R00042, Chen2025TrackSQL) | Marca las columnas del turno anterior para un enlace dinámico (con entrenamiento) | La idea de marcar lo heredado | B1 (FR-022); FR-008 | Precedente con entrenamiento hallado en la verificación de novedad del estado | Sin entrenamiento; en B1, también valores y uniones; en B2 y C, con memoria y reglas |
| ISTSQL (R01029, Wang2021Tracking) | Estado del esquema por columna, extraído del último SQL predicho (con entrenamiento) | Actualizar el estado desde el SQL predicho | B1 (FR-022); B2 y C (FR-005) | Idea más cercana al estado propuesto (verificación de novedad) | Memoria de varios turnos, valores y uniones; no se codifica ni se entrena |
| STAR (R00096, Cai2022STAR) | Seguimiento del estado del esquema como objetivo de preentrenamiento | El concepto de estado del esquema | B2, C | Precedente hallado en la verificación de novedad | El estado es un objeto en inferencia |
| **Rose-SQL** (R00033, Zhou2026RoseSQL) | *Role-State*: roles estructurales del SQL inferidos por el LLM, que sirven de plan intermedio del razonamiento y para elegir ejemplos | — | Diferenciación del nivel 2 | Precedente **sin entrenamiento** más cercano al estado (verificación de novedad) | Representa el subesquema (con valores), lo actualizan reglas deterministas, persiste entre turnos y guía la vinculación y la edición (Anexo 2, §3) |
| Lee et al. (R00370) y Guo et al. (R00524, Guo2025Evaluating) | Agentes sin entrenamiento con vinculación explícita (en R00524, poda del esquema activa por encima de un umbral de tamaño, p. 15) | — | Diferenciación del nivel 1 | Los más cercanos a la composición de A: tres de sus cuatro ingredientes en los campos codificados (Anexo 2, §5) | Les falta la edición del SQL previo |

**Formulación de la novedad.** Nivel 1: la composición es nueva como combinación, no por sus piezas: no se identificó en
los campos codificados de los 72 estudios multiturno ningún estudio que reúna sus cuatro ingredientes (auditoría manual
de los estudios con al menos dos ingredientes: `tesis/00-justificacion/datos/v2/auditoria_composicion_A.md`). Nivel 2:
adaptación, no invención; se lleva el estado del esquema, conocido en sistemas entrenados, a un agente sin entrenamiento
como objeto explícito y trazable que guía la vinculación y la edición; su memoria de varios turnos es un rasgo del diseño
que se analiza de forma exploratoria (decisión F2). La asignación de roles a las columnas no es nueva
(ISTSQL, Rose-SQL); lo nuevo es su combinación con valores, memoria, reglas deterministas y los dos usos. Límites de las
búsquedas: los declarados en `tesis/00-justificacion/novedad_estado_esquema.md` y en el Anexo 2, §5.

## Definición del estado explícito del esquema

**Definición.** El *estado explícito del esquema* es un registro estructurado, externo al modelo y versionado por turno,
de los elementos del esquema que el diálogo tiene activos: tablas, columnas con su rol, valores de filtro y uniones, con
el turno en que cada elemento apareció y los turnos transcurridos desde su último uso («edad»). Se deriva **solo** del
SQL ejecutado del turno: ni los valores que devuelven las herramientas ni las decisiones del vinculador lo modifican
(decisión D2); lo actualizan reglas deterministas (sin LLM) y el agente lo lee como un objeto, no lo infiere del texto.

**Qué no es:**

| Forma de contexto del esquema | Dónde aparece | Qué conserva | Memoria |
|---|---|---|---|
| Implícita: historial y SQL_t-1 en el *prompt*; el LLM deduce qué sigue activo | Configuraciones P, R y A | Nada explícito | La del texto del *prompt* |
| Arrastre de un turno: elementos de SQL_t-1, marcados | Configuración B1 (con los mismos campos que el estado); con entrenamiento, Track-SQL (R00042) e ISTSQL (R01029) | Elementos del último SQL | Un turno |
| Codificada en representaciones neuronales | ISTSQL (R01029), STAR (R00096), Track-SQL (R00042) | Depende del modelo | Depende del modelo |
| **Explícita con memoria** (esta propuesta) | Configuraciones B2 (solo vinculación) y C (vinculación y edición) | Tablas, columnas con rol, valores, uniones, origen y edad | Varios turnos, con retirada por edad |

**Modelo de datos (por turno t).**

| Elemento | Atributos | Fuente en SQL_t |
|---|---|---|
| Tabla | nombre, turno de origen, edad | `FROM`, `JOIN` y subconsultas |
| Columna | tabla.columna, roles (selección, filtro, agrupación, orden), turno de origen, edad | Cláusulas `SELECT`, `WHERE`/`HAVING`, `GROUP BY`, `ORDER BY` |
| Valor de filtro | tabla.columna, operador, valor, turno de origen, edad | Predicados de `WHERE`/`HAVING` |
| Unión | (clave foránea, clave primaria), turno de origen, edad | Condiciones `JOIN … ON` |
| Versión | t | — |

**Invariantes.** Se deriva solo del SQL ejecutado por el agente, nunca del SQL de referencia; toda columna, valor o
unión pertenece a una tabla del estado; mismo estado de partida y mismo SQL_t producen el mismo estado y la misma traza
(SC-004); en t = 1 el estado está vacío.

**Reglas de transición** (las aplica `actualizar_estado` tras ejecutar el SQL_t; θ es el umbral de edad, elegido en el
piloto entre {1, 2, 3} sobre SParC *train*, con valor inicial θ = 2, y fijo antes de la evaluación, FR-019; θ = 0 se
excluye porque equivaldría al control B1):

| Situación del elemento | Regla |
|---|---|
| Aparece en SQL_t y no estaba en el estado | **Añadir**: origen = t, edad = 0 |
| Aparece en SQL_t y ya estaba | **Conservar**: edad = 0; los roles de la columna pasan a ser los de SQL_t |
| Estaba en el estado y no aparece en SQL_t | **Envejecer**: edad + 1 |
| Edad > θ | **Retirar** |
| SQL_t no comparte ninguna tabla con el estado (cambio de tema) | **Reinicio**: se retiran todos los elementos que no aparecen en SQL_t; no depende de que el paso 5 edite o genere SQL directo |
| SQL_t no analizable | El estado no cambia; se registra la incidencia (SC-011) |

Cada transición produce una traza (elementos añadidos, conservados, envejecidos y retirados, con el SQL que la causó).
SParC solo contiene consultas, de modo que las sentencias que modifican la base (DML) o el esquema (DDL) quedan fuera del
alcance (decisión O2).

**Lo que ve el LLM (serialización).** Un bloque de texto con formato fijo que lista las tablas del estado con sus
columnas (rol, origen y edad), los valores de filtro y las uniones, ordenado de menor a mayor edad. El formato exacto se
decide en `speckit-plan` (Hito 2) y es el mismo en la vinculación y en la restricción de la edición.

**Fuera del estado:** la intención del usuario, los actos de diálogo, los resultados de las consultas, los valores
devueltos por las herramientas, las decisiones del vinculador y el SQL de referencia.

## Modelo conceptual

Los diagramas de A, B1, B2 y C, con el tipo de cada paso (LLM, código determinista o *embeddings*) y las entradas y
salidas de cada uno, están en el [Anexo 1](anexos/modelo_conceptual.md). Comparten los pasos 0, 2, 3, 3a, 5, 6, 6a y 7 y
difieren solo en cómo llega el contexto del esquema a la vinculación y a la edición (pasos 1, 4 y 8, todos
deterministas); las llamadas al LLM son las mismas y lo que cambia es lo que reciben. Todas se ejecutan en SParC
(decisión O2).

| Configuración | Qué es | Papel | Hipótesis |
|---|---|---|---|
| P (piso) | Concatenación completa de las preguntas anteriores + esquema completo → SQL directo; una llamada al LLM, sin ejemplos (FR-024) | Práctica más usada del pilar de restauración del contexto | Descriptiva |
| R (referente) | Reimplementación controlada de CoE-SQL (R00072) con el modelo base de este trabajo (FR-024) | Sistema existente de la RSL | HR |
| A (base) | Composición sin estado: FR-001, FR-003, FR-007, FR-009 a FR-012, FR-021 | Nivel 1 de aporte | H1, HR; H3 (exploratoria) |
| B1 (control) | A + arrastre de un turno de SQL_t-1 con los campos del estado (FR-022) | Alternativa existente, con los mismos campos que el estado | H1b (exploratoria) |
| B2 (estado en la vinculación) | A + estado con memoria usado solo en la vinculación (FR-004 a FR-006, FR-008) | Aísla la memoria y separa el uso en la edición | H1c; H1b (exploratoria) |
| C (propuesta) | B2 + el estado restringe el subesquema que recibe la edición (FR-023) | Nivel 2 de aporte completo | H1, H1c; H3, E1 (exploratorios) |

En A, B1 y B2, la edición recibe el esquema completo más los elementos vinculados; en C, solo el subesquema restringido
(FR-023).

**Componentes por configuración.** Cómo define cada configuración cada componente («—»: no lo tiene). R se describe
según su extracción en la RSL (R00072: todas las preguntas y respuestas previas, sin vinculación explícita, sin
retroalimentación de ejecución; §3 y §3.5, pp. 3–4).

| Componente | Tipo | P | R | A | B1 | B2 | C |
|---|---|---|---|---|---|---|---|
| Preguntas anteriores | Soporte (FR-001) | Todas, concatenadas | Todas, concatenadas | Últimas k | Últimas k | Últimas k | Últimas k |
| SQL anterior predicho | Soporte (FR-003) | — | Todos los anteriores | SQL_t-1 como base de edición | Igual que A | Igual que A | Igual que A |
| Contexto del esquema heredado (paso 1) | Control / **Innovador** | — (implícito) | — (implícito) | — (implícito) | Arrastre de SQL_t-1: tablas, columnas con rol, valores y uniones, sin memoria (FR-022) | **Estado explícito con memoria** (FR-004, FR-005) | **Estado explícito con memoria** |
| Vinculación (pasos 2–3) | Soporte (FR-007) / **Innovador** (FR-008) | — (esquema completo) | — (esquema completo) | *Embeddings* + vinculación paso a paso | Como A + elementos arrastrados marcados | Como A + **subesquema activo primero** (qué usa: conservar, añadir o retirar; no cambia el estado) | Igual que B2 |
| Exploración del esquema y valores (paso 3a) | Soporte parcial (FR-009) | — | — | Herramientas; valores al contexto del turno | Igual que A | Igual que A (los valores no entran en el estado) | Igual que A |
| Esquema que recibe la edición (paso 4) | **Innovador** (FR-023) | Completo | Completo | Completo + vinculados | Completo + vinculados | Completo + vinculados | **Subesquema restringido**: estado + vinculados + candidatos + vecinos por clave foránea |
| Generación del SQL (paso 5) | Soporte (FR-003) | Directa, una llamada | Cadena de ediciones + SQL | Cadena de ediciones + SQL (o directa si la pregunta es nueva) | Igual que A | Igual que A | Igual que A |
| Ejemplos *few-shot* | Soporte (FR-021) | — | Aleatorios de *train* (como se publica) | Fijos de SParC *train* | Los mismos que A | Los mismos que A | Los mismos que A |
| Uniones | Ingeniería (FR-010) | Inferidas por el LLM | Inferidas por el LLM | Inferidas por el LLM | Inferidas (con las uniones arrastradas a la vista) | Inferidas (con las del estado a la vista) | Igual que B2 |
| Ejecución y reintento (pasos 6–6a) | Ingeniería (FR-011) | — | — | Un reintento con el error | Un reintento | Un reintento | Un reintento |
| Actualización del estado (paso 8) | **Innovador** (FR-005) | — | — | — | — (se recalcula cada turno) | Reglas deterministas + traza | Igual que B2 |
| Orquestación | Decisión (FR-006) | *Prompt* único | *Prompt* único | Agente con herramientas y contrato común | Igual que A | Igual que A | Igual que A |

**Qué cambia de una configuración a la siguiente** (por qué importa cada una: sección «Justificación de la propuesta
por configuración»):

- **P → R:** la generación directa desde el historial concatenado pasa a ser la edición del SQL predicho anterior
  mediante cadenas de ediciones, con ejemplos *few-shot* (CoE-SQL, reimplementado con el modelo base).
- **R → A:** se añaden la vinculación explícita, las herramientas de exploración y de valores, un reintento y el
  historial acotado a k preguntas, como agente con contrato común (nivel 1).
- **A → B1:** solo el paso 1: arrastre de los elementos de SQL_t-1 (tablas, columnas con rol, valores, uniones), sin
  memoria.
- **B1 → B2:** el paso 1 pasa a ser el estado con memoria (edad, retirada y reinicio) y se añade el paso 8; solo cambia
  la memoria, no los campos.
- **B2 → C:** se añade el paso 4: el estado restringe también el esquema que recibe la edición (nivel 2 completo).

**Autonomía del agente (D-A3).** El LLM decide en dos puntos: qué herramientas de exploración llama durante la
vinculación (paso 3a) y cómo corrige el SQL tras un error (paso 6a). El orden de los pasos es fijo y produce un SQL por
turno. La composición que se reivindica es la elección y combinación de componentes como agente con herramientas, no la
planificación autónoma, que queda fuera del alcance.

## Justificación de la propuesta por configuración

**Alcance: un mecanismo innovador dentro de un marco evaluado.** La propuesta contiene **un solo mecanismo
innovador**, el estado explícito del esquema, que actúa en dos puntos del turno: la vinculación (FR-008) y la edición
(FR-023). Lo que se contrasta de forma confirmatoria es el estado en esos dos usos (H1) y el aporte de la restricción de
la edición (H1c); la memoria de varios turnos se implementa y se analiza de forma exploratoria (H1b), sin afirmar su
eficacia (decisión F2). Lo acompañan un marco que lo hace evaluable y un arnés que hace comparables los resultados. No se añaden más
componentes innovadores: la RSL no ofrece evidencia que los sustente y ampliarían el alcance de una tesis de pregrado sin
poder atribuir sus efectos. Cada configuración se justifica solo por lo que añade a la anterior, paso a paso (pasos del
[Anexo 1](anexos/modelo_conceptual.md); ejemplo en el [Anexo 3](anexos/ejemplo_trabajado.md)).

| Nivel de aporte | Configuración | Tipo |
|---|---|---|
| — (referencias) | P (piso), R (referente) | Diseño de evaluación |
| 1. Marco | A | Innovador como composición; componentes de soporte |
| — (control) | B1 | Ingeniería: alternativa existente con los campos del estado |
| 2. Componente | B2 (memoria) y C (memoria + restricción de la edición) | Innovador (adaptación) |
| 3. Arnés | Todas | Soporte RSL (brechas) |

### P — piso

Mide lo que logra, con el mismo modelo base, la clase más usada del pilar de restauración del contexto
(«Concatenación / historial», 42 de 72 estudios, efecto modesto): todo el historial y generación directa, sin
ejemplos. Es un piso mínimo sin ayudas, descriptivo (FR-024): no se interpreta como el efecto de concatenar frente a
acotar el historial, porque P carece también de ejemplos, vinculación, herramientas y reintento.

### R — referente

Es CoE-SQL (R00072): el único estudio multiturno que cumple los cuatro criterios de un referente justo (sin
entrenamiento, evaluado en SParC, con historial predicho y con código completo: 72 → 21 → 6 → 2 → 1; Anexo 2, §4), y su
técnica es la clase que sustenta la base de A. Como CoE-SQL usó GPT-3.5-turbo-16k (R00072), con el modelo base de este
trabajo es una **reimplementación controlada**, no una reproducción fiel (decisión D6): su tolerancia frente a las cifras
publicadas es de ±5 pp (SC-010, decisión E6) y el cambio de modelo se declara como limitación. Es la referencia de HR
(FR-024).

### A — marco (nivel 1)

**Por qué.** Ninguno de los 11 estudios multiturno de agentes se evalúa sin entrenamiento en SParC o CoSQL, y en los
campos codificados de los 72 estudios multiturno no se identificó ninguno que combine los cuatro ingredientes de A (sin
entrenamiento, SQL previo como base de edición, vinculación explícita y agentes); ninguno combina siquiera la edición del
SQL previo con agentes. Los más próximos, R00370 y R00524, carecen de la edición (Anexo 2, §5); la auditoría manual de los 22 estudios con al
menos dos ingredientes no halló ninguno con los cuatro ni, en el recuento estricto (sin los casos dudosos), con tres; de
R00370 solo se dispuso de un extracto, de modo que en ese estudio la ausencia no está confirmada sobre el texto completo
(`tesis/00-justificacion/datos/v2/auditoria_composicion_A.md`). Sus componentes se
exponen como herramientas con un contrato común (entradas y salidas declaradas, sustituibles), lo que permite activar o
retirar el estado en la comparación (D-A3). La composición es innovadora como combinación; ninguna pieza se reivindica.

**Por qué estos cuatro ingredientes.** Definen la composición y son los que se usan para comprobar su novedad (Anexo 2,
§5). Los demás componentes de A (historial acotado, reintento, uniones implícitas) también están, pero son práctica
común y no la distinguen.

| Ingrediente | Por qué se elige | Dónde |
|---|---|---|
| Sin entrenamiento | Restricción de factibilidad (D-A1: sin GPU); en la RSL es minoritario en multiturno (21 de 72 estudios) y la agenda lo señala como brecha («Trabajo sin entrenamiento en multiturno») | Todo el artefacto |
| SQL previo como base de edición | La clase de mayor efecto con soporte suficiente del pilar de estado del diálogo: «SQL / resultados previos», oportunidad, +6,67 pp en 8 estudios, confianza alta; era LLM +8,00 pp (n = 4) | Paso 5 (FR-003, FR-021) |
| Vinculación explícita | Clase de consenso: «Módulo de vinculación explícita», uso 54,2 %, +2,62 pp en 20 estudios, confianza alta; era LLM +7,98 pp (n = 6). Además, es el punto donde el estado se conecta (FR-008): sin vinculación explícita no habría dónde usarlo | Pasos 2–3 (FR-007) |
| Agentes con herramientas | Decisión D-A3: paradigma en crecimiento (6 de 47 estudios en 2024, 27 de 101 en 2025, 43 de 139 en 2026, año parcial) y propio de la era LLM en multiturno (11 estudios), sin evaluación sin entrenamiento en SParC o CoSQL; su contrato común de herramientas permite activar o retirar componentes en la comparación. Sin evidencia de eficacia frente a una canalización fija (límite declarado) | Orquestación (FR-006) |

**Pasos que añade respecto de R:**

| Paso | Qué hace | Por qué existe (evidencia) | Tipo | Veredicto |
|---|---|---|---|---|
| 0 | Entrada con las últimas k preguntas y SQL_t-1 predicho (FR-001, FR-013) | Clase «Gestión del historial y la memoria» (consenso); una ventana corta da la mayor ganancia en R00435 | Soporte RSL | S1–S4 ✓ (clase); apoyo parcial para la ventana k |
| 2 | Recuperación de candidatos por *embeddings* (FR-007) | Tipo *embeddings* en multiturno: +6,93 pp (n = 2) | Ingeniería | — |
| 3 | Vinculación paso a paso por *prompting* (FR-007) | Clase «Módulo de vinculación explícita» (consenso); ACT-SQL | Soporte RSL | S1–S4 ✓ (clase) |
| 3a | Exploración del esquema y búsqueda de valores (FR-009) | Los errores de vinculación de valores son la mayor categoría de fallos consistentes (R00370, p. 9) | Soporte RSL (parcial) | Falla S1 |
| 5 | Edición del SQL previo con ejemplos (FR-003, FR-021) | Clase «SQL / resultados previos» (oportunidad); CoE-SQL | Soporte RSL | S1–S4 ✓ |
| 6–6a | Ejecución y un reintento con el error (FR-011) | Práctica de 7 de los 11 agentes multiturno; una sola oportunidad de depuración en BIRD-Interact (R00373) | Ingeniería | No es aporte |
| — | Uniones inferidas por el LLM (FR-010) | Práctica en 55 de 72 estudios | Ingeniería | — |
| — | Orquestación como agente con herramientas (FR-006) | D-A3: tendencia del paradigma y hueco de evaluación | Decisión | Sin evidencia de eficacia |

**Prueba.** HR: A frente a R. La conclusión se limita a «A frente a la reimplementación de R»: no se atribuye causalidad
a ningún ingrediente por separado ni al carácter de agente (decisión D11).

### B1 — control (arrastre de un turno)

**Por qué.** Responde a la objeción más probable: que la mejora del estado se deba solo a señalar lo usado en el turno
anterior. B1 es la forma sin entrenamiento de esa idea existente (Track-SQL, ISTSQL) y, para que el control sea justo,
lleva **los mismos campos que el estado** (tablas, columnas con rol, valores y uniones de SQL_t-1), aunque sus fuentes
no guardan valores ni uniones: así, B1 frente a B2 solo difiere en la memoria (decisión D1).

**Paso que añade respecto de A:**

| Paso | Qué hace | Fuente | Tipo |
|---|---|---|---|
| 1 | Marca en la entrada del vinculador los elementos de SQL_t-1; se recalcula cada turno (FR-022) | Track-SQL marca las columnas del turno anterior con `[SN]` (R00042, §2.2, p. 3); el estado de ISTSQL se toma por columna del último SQL predicho (R01029, pp. 2 y 4) | Ingeniería (control) |

**Prueba.** Referencia de H1b (exploratoria).

### B2 — estado con memoria en la vinculación (nivel 2, primera parte)

**Por qué.** El problema documentado es perder entre turnos *qué* se pidió: en R00370 (p. 9), el 75,0 % de los fallos
inconsistentes omite restricciones de turnos anteriores, y sus autores proponen una representación explícita del estado
de la consulta como trabajo futuro. El estado del esquema existe con entrenamiento (ISTSQL, Track-SQL, STAR), no sin él,
y el trabajo sin entrenamiento es minoritario en multiturno (21 de 72). La clase «Grafo / estado estructurado» es de
efecto modesto (+2,45 pp en 12 estudios; subconjunto con estado explícito +1,95 pp, n = 6): motiva, no sustenta. B2 aísla
el valor de la **memoria de varios turnos** frente a B1 y separa el uso del estado en la vinculación del uso en la
edición (C). En SParC, con historial perfecto, la memoria de más de un turno solo haría falta en pocos turnos de
seguimiento (columnas 2,4 %, valores 1,2 %, tablas 1,2 %, con θ = 3; `informe_paso4.md`, §2); por eso H1b es
exploratoria y el piloto mide cuánto aporta con historial predicho (decisión E1).

**Pasos que cambia o añade respecto de B1:**

| Paso | Qué hace | Por qué (motivación) | Tipo |
|---|---|---|---|
| 1 | Lee el estado explícito (con origen y edad) en lugar del arrastre de un turno (FR-004) | Recuperar lo omitido por error durante θ turnos (Anexo 3, caso 2) | **Innovador** |
| 3 | La vinculación recibe primero el subesquema activo y decide qué usa en el turno; la decisión se registra y no cambia el estado (FR-008) | Hacer explícito lo heredado; idea de marcado de Track-SQL, aquí con memoria | **Innovador** |
| 8 | Actualiza el estado con reglas deterministas desde el SQL ejecutado, con traza (FR-005) | Reproducibilidad y trazabilidad (SC-004); precedente con entrenamiento: ISTSQL | **Innovador** (reglas) + Ingeniería (analizador) |

**Prueba.** Referencia de H1c; H1b (B2 frente a B1), exploratoria.

### C — propuesta completa (nivel 2, segunda parte)

**Por qué.** El coste de contexto crece con los turnos en 36 de 72 estudios; si el estado ya identifica el subesquema
relevante, la edición no necesita el esquema completo y recibe menos elementos irrelevantes.

**Paso que añade respecto de B2:**

| Paso | Qué hace | Por qué (motivación) | Tipo |
|---|---|---|---|
| 4 | Restringe el esquema que recibe la edición: estado no retirado + vinculados + candidatos por *embeddings* + vecinos por clave foránea (FR-023) | Menos esquema irrelevante para el editor; los candidatos reducen el riesgo de ocultar una tabla necesaria (decisión D7): sin vinculador ni candidatos, el estado y sus vecinos ya cubren todas las tablas necesarias en el 97,2 % de los turnos de seguimiento de SParC dev (`informe_paso4.md`, §3) | **Innovador** |

Las llamadas al LLM no cambian: lo que cambia es lo que reciben. Diferenciación con Rose-SQL, el precedente sin
entrenamiento más cercano: Anexo 2, §3.

**Prueba.** H1 (C frente a A) y H1c (C frente a B2); H3 y E1, exploratorios.

### Arnés (nivel 3, común a todas las configuraciones)

**Por qué.** Cada práctica responde a una brecha o a un indicador de evaluación de la RSL; ninguna es nueva por
separado, y lo nuevo es aplicarlas juntas a sistemas sin entrenamiento de la era LLM. Es un aporte de soporte, no
innovador.

| Práctica | FR | Brecha o indicador que atiende |
|---|---|---|
| Historial predicho | FR-013 | Historial predicho en 33 de 72; tipo no declarado en 18 de 72 (brecha 2) |
| Resultados por turno | FR-014 | Desagregados por turno en 14 de 72 (19,4 %) (brecha 2) |
| QM e IM además de EX | FR-015 | Métricas por interacción en 11 de 36 estudios de la era LLM frente a 25 de 36 pre-LLM (brecha 1) |
| Coste por turno | FR-016 | Ningún coste reportado en 45 de 72 (62,5 %) (indicador) |
| Modelo, versión y fecha; contaminación | FR-017 | Contaminación discutida en 7 de 72 (9,7 %); versión del modelo en 14 de 72 (brecha 5) |
| Mismo modelo base, P, R y resultados publicados | FR-018, FR-024, FR-026 | Línea de trabajo futuro «reportar ablaciones con el mismo modelo base»; *benchmarks* compartidos entre eras (brecha 3) |

**Prueba.** SC-001 a SC-004b (proceso, siempre) y SC-010, SC-011 (pueden fallar).

## Clarifications

### Session 2026-10-21

- Q: ¿Con qué datos se ajustan los parámetros del piloto (k, *prompts*, umbral de «edad») sin solaparse con los que
  contrastan H1–H3? → A: piloto con una muestra de diálogos de SParC *train*; evaluación con SParC dev completo; ningún
  ajuste en BIRD-Interact Lite. *(BIRD-Interact queda fuera del alcance: decisión O2.)*
- Q: ¿Cómo se formula H2 si SParC y BIRD-Interact Lite usan métricas distintas? → A: ganancia relativa (C − A) / A,
  con IM en SParC y la tasa de éxito en BIRD-Interact Lite. *(Superada por las decisiones D3 y O2: H2 pasa al análisis
  exploratorio E1, solo en SParC.)*
- Q: ¿Cuántas veces se ejecuta cada configuración ante el no determinismo de los modelos por API? → A: decodificación
  determinista (temperatura 0), una ejecución completa por configuración y 3 repeticiones sobre una submuestra fija
  para estimar la variabilidad entre ejecuciones.
- Q: ¿Qué *tokens* cuentan por turno en H3? → A: todos los de entrada y salida de todas las llamadas al modelo del turno
  (vinculación, edición, reintento), incluidos los resultados de herramientas que entran en el contexto.
- Q (R4a): ¿Cuántos turnos permanece en el estado un elemento que deja de aparecer en el SQL predicho antes de
  retirarse (umbral θ)? → A: θ se elige en el piloto entre {1, 2, 3} sobre SParC *train* (valor inicial θ = 2, igual
  que k) y queda fijo antes de la evaluación; θ = 0 se excluye porque equivaldría al control B1.
- Q (R4a): ¿Cómo detecta el estado un cambio de tema y descarta los elementos anteriores? → A: regla determinista:
  si SQL_t no comparte ninguna tabla con el estado, se retiran todos los elementos que no aparecen en SQL_t; no depende
  de que el LLM edite o genere SQL directo.
- Q (R4a): ¿Cómo responde el estado a una sentencia DDL en BIRD-Interact Lite? → A: `CREATE` añade la tabla y sus
  columnas al esquema y al estado (origen = t, edad 0); `DROP` las retira de ambos; `ALTER` actualiza las columnas; las
  sentencias DML (`INSERT`, `UPDATE`, `DELETE`) cuentan como uso de la tabla (edad 0). *(Fuera del alcance tras O2;
  se conserva para un trabajo futuro con DySQL-Bench.)*
- Q (R4a): ¿En qué modo de BIRD-Interact Lite se evalúa el agente? → A: c-Interact como modo principal; a-Interact,
  exploratorio. *(Superada por O2.)*
- Q (R4a): ¿De dónde salen los ejemplos *few-shot* con cadenas de edición en BIRD-Interact Lite? → A: los mismos
  ejemplos fijos de SParC *train*. *(Superada por O2: solo SParC.)*

## User Scenarios & Testing *(mandatory)*

Actores: la **investigadora**, que ejecuta y analiza las evaluaciones, y el **guion del *benchmark***, que presenta las
preguntas de cada diálogo de SParC en orden. No hay usuarios reales ni simulados (D-A2).

### User Story 1 - Diálogo multiturno con historial predicho en SParC (Priority: P1)

La investigadora ejecuta la configuración base del agente (A, sin estado) sobre los diálogos de SParC. En cada turno, el
agente recibe la pregunta, las últimas preguntas y su propio SQL predicho del turno anterior, produce el SQL del turno y
lo ejecuta; el resultado se registra por turno y por diálogo.

**Why this priority**: es la base contra la que se mide todo lo demás y atiende por sí sola las brechas de evaluación
de base «declarada» (historial predicho, métricas por interacción, coste, versión del modelo).

**Independent Test**: ejecutar A sobre una muestra de diálogos de SParC *train* (piloto) y comprobar que se obtienen QM,
IM y EX por turno y agregados, con el SQL predicho como único historial y el registro completo de cada ejecución.

**Acceptance Scenarios**:

1. **Given** un diálogo de SParC de n turnos, **When** el agente responde el turno t + 1, **Then** su contexto contiene el
   SQL predicho del turno t y nunca el SQL de referencia.
2. **Given** una ejecución completa, **When** termina, **Then** se dispone de QM, IM y EX agregados y desglosados por
   número de turno (curva de degradación).
3. **Given** un SQL predicho que falla al ejecutarse, **When** el agente recibe el error, **Then** reintenta una sola vez
   con el mensaje de error y registra ambos intentos.

---

### User Story 2 - Comparación P/R/A/B1/B2/C en SParC (Priority: P2)

La investigadora ejecuta en SParC dev las configuraciones P (piso), R (reimplementación controlada de CoE-SQL), A (base),
B1 (arrastre de un turno), B2 (estado con memoria en la vinculación) y C (propuesta) con el mismo modelo, la misma
versión y los mismos parámetros de decodificación; contrasta la familia del nivel 2 (H1 → H1c) y la del nivel 1 (HR),
fijadas antes de ejecutar, y reporta H1b, H3 y E1 como análisis exploratorios.

**Why this priority**: es la única forma de atribuir un efecto a la composición (A frente a R) y al componente
innovador (C frente a A y frente a B2) (principio IV); sin la historia 1 no tiene base.

**Independent Test**: ejecutar las seis configuraciones sobre el mismo subconjunto y comprobar que A, B1, B2 y C
comparten todos los pasos salvo los propios (1, 4 y 8, Anexo 1), que B1 y B2 usan los mismos campos, y que el informe
contrasta las hipótesis con la regla de decisión fijada de antemano.

**Acceptance Scenarios**:

1. **Given** un turno de seguimiento que omite tablas o filtros de turnos anteriores, **When** se ejecutan B1 y B2,
   **Then** B1 solo marca los elementos de SQL_t-1 (con sus valores y uniones), y B2 entrega además los de turnos
   anteriores aún no retirados (edad ≤ θ), con su turno de origen.
2. **Given** el SQL ejecutado del turno t, **When** se actualiza el estado, **Then** la transición (añadir, conservar,
   envejecer, retirar, reiniciar) es determinista, reproducible y queda trazada.
3. **Given** los resultados de R, **When** se comparan con las cifras publicadas por R00072, **Then** se informa si
   quedan dentro de la tolerancia fijada (SC-010).
4. **Given** los resultados, **When** H1 no muestra efecto, **Then** se reporta como resultado y H1c solo se reporta como
   exploratoria; HR se contrasta en su propia familia, con independencia del resultado de H1.

---

### User Story 3 - Coste y trazabilidad de cada ejecución (Priority: P3)

Antes de cada ejecución completa, la investigadora obtiene una estimación de su coste; después, dispone de *tokens* de
entrada y salida, latencia y coste en USD por turno y por configuración, y del registro de modelo, versión, fecha,
parámetros de decodificación y semilla.

**Why this priority**: atiende el indicador de coste y hace reproducibles y auditables los resultados; es transversal a
las historias 1 y 2.

**Independent Test**: ejecutar un diálogo y comprobar que la estimación previa y el registro posterior existen y son
completos.

**Acceptance Scenarios**:

1. **Given** una ejecución completa planificada, **When** se solicita, **Then** se muestra el coste estimado antes de
   iniciarla.
2. **Given** dos configuraciones ejecutadas, **When** se comparan, **Then** el coste por turno es comparable entre ellas.

---

### Edge Cases

- **Error propagado por el estado:** si el SQL predicho del turno t es erróneo, el estado hereda el error; la «edad» y
  el reinicio permiten retirarlo y el historial predicho mide este efecto (riesgo propio del componente innovador).
- **Cambio de tema:** el paso 5 puede generar SQL directo en lugar de editar; en B2 y C, si el SQL resultante no
  comparte ninguna tabla con el estado, el estado se reinicia (después del turno, no antes; Anexo 3, caso 1). En SParC
  dev ocurre en el 1,2 % de los turnos de seguimiento (`informe_paso4.md`, §2).
- **SQL no analizable:** el estado no se actualiza en ese turno y el incidente se registra (SC-011).
- **Reintento fallido:** si el reintento también falla, el turno se registra como fallido y el diálogo continúa con ese
  SQL como historial predicho.
- **Tabla necesaria fuera del subesquema restringido (C):** si ni el estado, ni la vinculación, ni los candidatos por
  *embeddings* incluyen una tabla que el turno necesita, la restricción (FR-023) la oculta al editor. Mitigación
  (decisión D7): el subesquema incluye los candidatos por *embeddings*; su recuerdo frente a los elementos del SQL de
  referencia se mide fuera de línea, sin usar la referencia durante la inferencia.

## Requirements *(mandatory)*

### Functional Requirements

**PI1 — Restauración del contexto**

- **FR-001** [Soporte RSL] El agente MUST recibir en cada turno las últimas k preguntas del diálogo y el SQL predicho del
  turno anterior, no el historial completo concatenado; k se elige en el piloto entre {1, 2, 3, todas} (FR-019; punto de
  partida k = 2). *Evidencia:* clase «Gestión del historial y la memoria» (PI2 en el artículo): consenso, uso 63,9 %
  (46 de 72), +4,16 pp en 12 estudios, confianza alta; era LLM +5,19 pp (n = 8). La concatenación completa: +0,60 pp en
  3 estudios («efecto modesto»). R00435 (Tummalapenta2026Memory): una ventana de 2 turnos da la mayor ganancia (p. 10,
  tabla 6; p. 11, tabla 8). *Veredicto:* S1–S4 ✓ para la clase; **apoyo parcial** para la ventana k, que procede de un
  solo estudio y se elige en el piloto (decisión D10).
- **FR-002** [Ingeniería: alcance] El artefacto MUST NOT incluir un módulo propio de reescritura de la pregunta ni de
  clasificación del discurso. *Evidencia del descarte:* reescritura «marginal», +1,95 pp, era LLM −4,75 pp (n = 1);
  análisis del discurso «oportunidad», +7,25 pp en 4 estudios, pero solo 2 en la era LLM. Queda como trabajo futuro.

**PI2 — Estado del diálogo**

- **FR-003** [Soporte RSL] El agente MUST usar el SQL predicho anterior como base de edición: produce el SQL actual como
  una cadena de ediciones o, si la pregunta es nueva, genera SQL directo. *Evidencia:* clase «SQL / resultados previos»:
  oportunidad, +6,67 pp en 8 estudios, confianza alta; era LLM +8,00 pp (n = 4). Referente: R00072 CoE-SQL
  (Zhang2024CoESQL), sin entrenamiento, evaluado con historial predicho (§3.1–3.5, pp. 3–4). *Veredicto:* S1–S4 ✓.
  La edición la realiza el LLM en todas las configuraciones: en inferencia predice la cadena de ediciones y después el
  SQL (R00072, §3.5, p. 4); ningún componente determinista aplica ediciones.
- **FR-004** [Innovador] En las configuraciones B2 y C, el artefacto MUST mantener un **estado del esquema** explícito
  y versionado por turno según la sección «Definición del estado explícito del esquema». *Prueba:* C frente a A (H1);
  B2 frente a B1 (H1b, exploratoria).
- **FR-005** [Innovador (reglas) + Ingeniería (análisis del SQL)] En B2 y C, el estado MUST actualizarse de forma
  determinista, sin LLM, solo a partir del SQL ejecutado del turno, con las reglas de la tabla «Reglas de transición»;
  cada transición MUST quedar trazada, y el analizador de SQL MUST alcanzar la tasa mínima de análisis de SC-011.
  *Precedente con entrenamiento:* R01029 (Wang2021Tracking), cuyos actualizadores deterministas extraen los valores del
  estado del último SQL predicho (pp. 2 y 4). *Prueba:* reproducibilidad (SC-004); H1, H1c.
- **FR-006** [Decisión: D-A3] El estado MUST exponerse al agente como memoria de trabajo mediante herramientas de
  lectura y actualización, con la misma interfaz que el resto de herramientas.
- **FR-021** [Soporte RSL: referente de FR-003] La edición MUST usar ejemplos *few-shot* con cadenas de edición, como
  CoE-SQL: ejemplos de SParC *train* cuyas cadenas se extraen fuera de línea con un algoritmo determinista de
  comparación de árboles sintácticos (R00072, §3.3, pp. 3–4). Los ejemplos son fijos e iguales en A, B1, B2 y C; ninguno
  procede de los datos de evaluación; su número se fija en el piloto (FR-019). *Veredicto:* hereda el de FR-003.
- **FR-022** [Ingeniería: control experimental] En la configuración B1, un componente determinista MUST extraer de
  SQL_t-1 sus tablas, columnas con rol, valores de filtro y uniones, y marcarlos en la entrada del vinculador, sin
  memoria de turnos anteriores y sin restringir la edición. *Fuentes de la idea (con entrenamiento):* R00042 Track-SQL
  (Chen2025TrackSQL), que marca las columnas del turno anterior con `[SN]` (§2.2, p. 3), y R01029 ISTSQL, cuyo estado
  toma los roles de las columnas solo del último SQL predicho (pp. 2 y 4). Los valores y las uniones, que esas fuentes no
  guardan, se incluyen para que B1 tenga los mismos campos que el estado y H1b mida solo la memoria (decisión D1). No es
  aporte; es la referencia de H1b.

**PI3 — Vinculación del esquema**

- **FR-007** [Soporte RSL (vinculación explícita) + Ingeniería (recuperación por *embeddings*)] El agente MUST vincular
  la pregunta al esquema sin entrenamiento, combinando recuperación por *embeddings* de tablas y columnas candidatas con
  vinculación paso a paso por *prompting*. *Evidencia:* clase «Módulo de vinculación explícita»: consenso, uso 54,2 %
  (39 de 72), +2,62 pp en 20 estudios, confianza alta; era LLM +7,98 pp (n = 6). Por tipo en multiturno (macros del
  artículo `\vtEmbeddingsRecuperacionMtMed`, `\vtLlmPromptingMtMed`): *embeddings* +6,93 pp (n = 2), *prompting*
  +2,08 pp (n = 4), según `latex/slr/numeros.tex`. Referente: R00086 ACT-SQL (Zhang2023ACTSQL), sin entrenamiento
  (§3.3, pp. 4–5). *Veredicto:* S1–S4 ✓ para la vinculación explícita (clase); la recuperación por *embeddings* es una
  elección de ingeniería, sin soporte suficiente por tipo (decisión D10).
- **FR-008** [Innovador] En B2 y C, el vinculador MUST recibir primero el subesquema activo del estado y decidir qué
  elementos usa en el turno (conservar, añadir o retirar), junto con los candidatos recuperados; su decisión se registra,
  pero no modifica el estado, que solo cambia con el SQL ejecutado (decisión D2). *Prueba:* H1; H1b (exploratoria).
- **FR-009** [Soporte RSL: apoyo parcial] El agente MUST disponer de herramientas para explorar el esquema y buscar
  valores en la base; los valores recuperados entran en el contexto del turno, no en el estado (decisión D2).
  *Evidencia:* clase «Enriquecimiento del esquema y del contenido»: efecto modesto, +2,53 pp en 11 estudios, confianza
  alta; era LLM +2,53 pp (n = 7). Falla S1; se incluye por el problema documentado: en R00370 (Lee2025Conversation),
  «Value Linking Errors» son la mayor categoría de fallos consistentes (51,9 %, p. 9). Fija en todas las configuraciones.
- **FR-010** [Ingeniería: práctica] Las uniones MUST inferirse por el LLM a partir de las claves foráneas presentes en
  el contexto, sin enrutamiento algorítmico. *Evidencia:* inferencia implícita en 55 de 72 estudios; la algorítmica
  aparece en 2 de 72 sin clase de efecto. El enrutamiento simbólico queda fuera del alcance.
- **FR-023** [Innovador] En C, la edición MUST recibir solo el subesquema restringido: elementos del estado no
  retirados, elementos vinculados en el turno, candidatos recuperados por *embeddings* (paso 2) y sus vecinos por clave
  foránea, en lugar del esquema completo (decisión D7). El recuerdo del subesquema restringido frente a los elementos del
  SQL de referencia MUST medirse fuera de línea, sin usar la referencia en la inferencia; sin vinculador ni candidatos,
  el estado y sus vecinos ya cubren todas las tablas necesarias en el 97,2 % de los turnos de seguimiento de SParC dev
  (`informe_paso4.md`, §3), cifra calculada con el SQL de referencia como historial perfecto. En el piloto, el recuerdo
  MUST medirse con el estado construido desde el SQL predicho, por tablas, columnas, valores y uniones, y cada elemento
  necesario excluido se registra como fallo atribuible a C (objeción N06). *Prueba:* C frente a B2 (H1c); C frente a A
  (H1).

**PI4 — Verificación y corrección**

- **FR-011** [Ingeniería: robustez] El agente MUST ejecutar el SQL mediante una herramienta y, ante un error de
  ejecución, reintentar **una** vez con el mensaje de error. Fijo en A, B1, B2 y C; no se reivindica como aporte;
  coincide con la única oportunidad de depuración por subtarea de BIRD-Interact (R00373, p. 5). *Evidencia:* práctica
  de 7 de los 11 estudios multiturno de agentes; clase «Autocorrección / retroalimentación de ejecución»: efecto
  modesto, +1,23 pp en 12 estudios, confianza moderada; era LLM +0,95 pp (n = 9). *Veredicto:* falla S1 (y no es
  aporte).
- **FR-012** [Decisión: D-A2] El artefacto MUST NOT interactuar con usuarios reales ni simulados: en SParC, las
  preguntas las presenta el guion del *benchmark* en orden y el agente no pide aclaraciones (decisión O2).

**PI5 — Evaluación (arnés)**

- **FR-013** [Soporte RSL: brecha 2, «declarada»] Toda evaluación MUST usar historial predicho: el SQL predicho del
  turno t alimenta el turno t + 1 en todas las configuraciones; si se reporta el historial de referencia, solo como cota
  etiquetada. *Evidencia:* historial predicho en 33 de 72 estudios; tipo de historial no declarado en 18 de 72.
- **FR-014** [Soporte RSL: brecha 2, «declarada»] El arnés MUST reportar resultados por turno (curva de degradación)
  además de los agregados. *Evidencia:* resultados desagregados por turno en 14 de 72 (19,4 %).
- **FR-015** [Soporte RSL: brecha 1, «declarada»] El arnés MUST calcular métricas por pregunta y por interacción (QM e
  IM por coincidencia exacta; EX por ejecución); IM es la métrica principal de las hipótesis y QM y EX, secundarias
  (decisión E2). *Evidencia:* métricas por interacción en 11 de 36 estudios de la era LLM, frente a 25 de 36 pre-LLM.
- **FR-016** [Soporte RSL: indicador de coste, no es una brecha de la agenda] El arnés MUST registrar *tokens* de
  entrada y salida, latencia y coste en USD por turno y por configuración (sumando todas las llamadas al modelo del
  turno), y MUST estimar el coste antes de cada ejecución completa. *Evidencia:* ningún coste reportado en 45 de 72
  (62,5 %); coste de contexto que crece con los turnos en 36 de 72 (50,0 %).
- **FR-017** [Soporte RSL: brecha 5, «declarada»] Cada ejecución MUST registrar modelo, versión, fecha, parámetros de
  decodificación y semilla; la posible contaminación de los *benchmarks* se declara como limitación. *Evidencia:*
  contaminación discutida en 7 de 72 (9,7 %); fecha o versión del modelo reportada en 14 de 72.
- **FR-018** [Diseño de evaluación: principio IV] El arnés MUST ejecutar todas las configuraciones con el mismo modelo
  base, versión, datos y parámetros, y A, B1, B2 y C además con los mismos ejemplos *few-shot*, de modo que B1, B2 y C
  difieran de A solo en sus pasos propios (1, 4 y 8, Anexo 1). Responde a la línea de trabajo futuro del artículo
  «reportar ablaciones con el mismo modelo base». Repeticiones: decodificación determinista (temperatura 0) y una
  ejecución completa por configuración; además, 3 repeticiones de cada configuración sobre una submuestra fija de
  diálogos (tamaño fijado con la estimación de coste, E7) para estimar la variabilidad entre ejecuciones, que se reporta
  junto a las diferencias entre configuraciones.
- **FR-019** [Diseño de evaluación: principio III] Las hipótesis confirmatorias y su regla de decisión MUST fijarse y
  registrarse antes de la primera ejecución completa; todo análisis posterior se etiqueta como *post hoc* (decisión
  D4). Estructura (decisión F3): dos **familias** independientes, cada una con α = 0,05 porque responden a preguntas
  distintas, sin corrección entre ellas (declarado): la del **nivel 2**, H1 → H1c, en la que H1c solo se contrasta si H1
  muestra efecto (*gatekeeping*), y la del **nivel 1**, HR, sola. Regla (decisión F1): para cada diferencia en IM se usa
  remuestreo (*bootstrap*) pareado por diálogo de SParC dev (422 diálogos) con intervalo de confianza del 95 %; la
  decisión confirmatoria es **efecto** (el intervalo excluye 0). La diferencia de **3 pp en IM** es un umbral de
  **interpretación** (decisión E2): se informa si la estimación puntual lo alcanza. Con 422 diálogos, la diferencia
  mínima detectable es de 3,0 a 7,5 pp según la discordancia entre configuraciones (`informe_paso4.md`, §6), mayor que
  los efectos de la RSL para el estado estructurado (+1,95 a +2,45 pp); el piloto estima la discordancia de cada
  contraste y la diferencia detectable resultante se declara antes de ejecutar. Un resultado nulo es posible y se
  reporta como tal. Separación de datos: todos los parámetros ajustables (k, θ, número de ejemplos, *prompts*) se fijan
  en un piloto con una muestra de diálogos de SParC *train*; la evaluación usa SParC dev completo (el conjunto de prueba
  de SParC no es público). Ningún diálogo de evaluación se usa para ajustar.
- **FR-024** [Diseño de evaluación] El arnés MUST incluir dos configuraciones de referencia: **P** (concatenación
  completa de las preguntas anteriores con el esquema completo y generación directa del SQL en una sola llamada, sin
  ejemplos *few-shot*; la clase «Concatenación / historial» es la más usada del pilar de restauración del contexto: 42 de
  72 estudios, efecto modesto) y **R** (reimplementación controlada de CoE-SQL, R00072, con el modelo base de este
  trabajo; decisión D6). P es descriptiva; R es la referencia de HR, con la tolerancia de SC-010. La fidelidad de R se fija por su estructura, no
  por sus resultados: *prompt* y reglas de edición de R00072 (versión registrada), número y forma de selección de los
  ejemplos como se publican y semilla registrada; la tolerancia de SC-010 es un diagnóstico, no una validación de
  fidelidad (objeción N04).
- **FR-025** [Diseño de evaluación] El arnés MUST reportar como análisis exploratorios (decisiones E1 y E3): H1b, la IM
  de B2 frente a B1, junto con la frecuencia, medida en el piloto con historial predicho, con que el agente omite
  elementos que el estado conserva; el uso del estado en la vinculación, la IM de B2 frente a A (sin ejecuciones
  adicionales); H3, los *tokens* por turno de C frente a A; y E1, la ganancia de C sobre A según el número de tablas del
  esquema en SParC dev.
- **FR-026** [Diseño de evaluación] El informe MUST incluir una tabla de contexto con los resultados **publicados** en
  SParC por sistemas pre-LLM entrenados y por sistemas LLM sin entrenamiento de la RSL, transcritos de sus fuentes con
  página y etiquetados como no comparables (modelo, entrenamiento y tipo de historial distintos).

**Alcance del *benchmark***

- **FR-020** [Ingeniería: elección justificada] SParC (Yu2019SParC) MUST ser el único *benchmark* (decisión O2).
  *Justificación:* SParC o CoSQL en solo 12 de 36 estudios de la era LLM (brecha 3, «declarada»); 0 de los 11 estudios
  multiturno de agentes lo usan sin entrenamiento (solo R00030, con entrenamiento); su SQL de referencia es público y
  permite medir QM, IM y EX con historial predicho. Fuera del alcance: BIRD-Interact Lite (R00373), porque su versión
  pública no incluye el SQL de referencia ni los casos de prueba; DySQL-Bench (R00019), porque exige varias acciones
  SQL por turno y un agente que planifica; y CoSQL (Yu2019CoSQL), que comparte las bases de SParC y añade coste sin
  añadir escala de esquema. Los tres se declaran como trabajo futuro.

### Key Entities *(include if feature involves data)*

- **Diálogo**: secuencia de turnos de SParC sobre una base de datos; tiene identificador, base y número de turnos.
- **Turno**: pregunta en lenguaje natural, SQL predicho, resultado de ejecución, intentos (máximo dos), métricas, coste y
  versión del estado usada.
- **Estado del esquema** (B2 y C): definido en la sección «Definición del estado explícito del esquema».
- **Elementos arrastrados** (B1): tablas, columnas con rol, valores y uniones extraídos de SQL_t-1; se recalculan en
  cada turno, sin memoria.
- **Transición de estado**: elementos añadidos, conservados, envejecidos y retirados entre t − 1 y t, con el SQL que la
  originó.
- **Configuración**: P, R, A, B1, B2 o C, con la lista de componentes activos.
- **Registro de ejecución**: configuración, modelo, versión, fecha, parámetros de decodificación, semilla, subconjunto,
  coste estimado previo y coste real.

## Success Criteria *(mandatory)*

### Measurable Outcomes

Hay dos clases de criterios (decisión D9). Los **criterios de proceso** (SC-001 a SC-004b, SC-005b, SC-006, SC-007,
SC-008, SC-010 y SC-011) deben cumplirse o, si fallan, declararse; SC-010 y SC-011 pueden fallar y responden a PE3, y
SC-005b, SC-006 y SC-007 reportan los análisis exploratorios. Los **criterios de resultado** (SC-005, SC-005c y SC-009)
son las hipótesis confirmatorias: cada una se reporta como aceptada (efecto, indicando si la estimación alcanza 3 pp), no
aceptada o con efecto en contra; no aceptarla es un resultado válido (principio IV), pero no se presenta como éxito.

- **SC-001**: El 100 % de los turnos evaluados usa historial predicho en todas las configuraciones, verificable en el
  registro.
- **SC-002**: Para cada configuración se reportan las métricas agregadas y por número de turno (QM, IM y EX; P de forma
  descriptiva).
- **SC-003**: El 100 % de las ejecuciones tiene registro completo (modelo, versión, fecha, parámetros de decodificación,
  semilla, coste por turno) y coste estimado previo.
- **SC-004**: El 100 % de las transiciones del estado es reproducible: repetir la actualización con el mismo SQL produce
  el mismo estado.
- **SC-004b**: Se reporta la variabilidad entre ejecuciones (3 repeticiones sobre la submuestra fija) de cada
  configuración; una diferencia entre configuraciones menor que esa variabilidad no se interpreta como efecto.
- **SC-005 (H1)**: Resultado del contraste de C frente a A en IM con historial predicho en SParC dev.
- **SC-005b (H1b, exploratoria)**: Se reportan la IM de B2 frente a B1 y la de B2 frente a A (uso del estado en la
  vinculación), con sus intervalos, y la frecuencia de omisiones que el estado conserva medida en el piloto.
- **SC-005c (H1c)**: Resultado del contraste de C frente a B2 en IM con historial predicho en SParC dev.
- **SC-006**: Se reporta el análisis exploratorio E1 (ganancia de C sobre A según el número de tablas del esquema).
- **SC-007 (H3, exploratoria)**: Se reportan los *tokens* por turno de C frente a A, contando todos los *tokens* de
  entrada y salida de todas las llamadas al modelo del turno (vinculación, edición, reintento), incluidos los resultados
  de herramientas que entran en el contexto.
- **SC-008**: El coste total de la evaluación no supera el presupuesto máximo de API en USD, que se fija, junto con el
  modelo base, con la estimación de coste (decisión E7, pendiente) y antes de la primera ejecución completa; ambos
  valores se registran en esta especificación.
- **SC-009 (HR)**: Resultado del contraste de A frente a R en IM con historial predicho en SParC dev.
- **SC-010**: La reimplementación de R queda a ±5 pp de las cifras publicadas por R00072 en SParC dev (70,3 % de EX(QM)
  y 50,5 % de EX(IM), p. 6) (decisión E6); si no, se declara y HR se interpreta solo frente a R reimplementado.
- **SC-011**: El analizador de SQL procesa al menos el 99 % de los SQL de referencia de SParC (decisión E6; en el paso 4,
  el 99,85 % de 10.228, `informe_paso4.md`, §4); los no analizables se registran por construcción SQL.

## Amenazas a la validez

| Tipo | Amenaza | Mitigación |
|---|---|---|
| Interna | El estado propaga errores del SQL predicho | Historial predicho (FR-013); edad y reinicio (Definición del estado) |
| Interna | No determinismo de los modelos por API | Temperatura 0 y 3 repeticiones (FR-018, SC-004b); la variabilidad entre ejecuciones no se incorpora al intervalo confirmatorio, que se refiere a la ejecución registrada (limitación declarada) |
| Interna | Ajuste sobre los datos de evaluación | Piloto en SParC *train* (FR-019) |
| Interna | Diferencias entre configuraciones ajenas al componente | Mismo modelo, datos, parámetros y ejemplos (FR-018); B1 y B2 con los mismos campos (FR-022) |
| De constructo | A frente a R cambia varias cosas a la vez (agente, vinculación, herramientas, historial) | HR prueba la composición en conjunto; la conclusión se limita a «A frente a la reimplementación de R» (D11) |
| De constructo | R con un modelo distinto del publicado | Reimplementación controlada con tolerancia de ±5 pp (SC-010) |
| De constructo | QM/IM penalizan SQL equivalentes | EX junto a QM/IM (FR-015) |
| Externa | Un solo *benchmark* con esquemas pequeños (mediana de 4 tablas y 21 columnas por diálogo en SParC dev, `informe_paso4.md`, §1) y sin cambios de esquema entre turnos | Declarado; E1 dentro de SParC; BIRD-Interact y DySQL-Bench como trabajo futuro (O2) |
| Externa | Sin usuarios reales; un solo modelo base; posible contaminación | Declarado (D-A2, D-A1, FR-017) |
| Externa | Autonomía limitada del agente (orden fijo, un SQL por turno) | Declarado; la planificación autónoma queda fuera del alcance |
| De conclusión | Potencia: diferencia mínima detectable de 3,0 a 7,5 pp en IM, mayor que los efectos de la RSL para el estado estructurado | Decisión por «efecto»; 3 pp como umbral de interpretación; discordancia estimada en el piloto y diferencia detectable declarada antes de ejecutar; resultado nulo reportado como tal (FR-019) |
| De conclusión | Varias hipótesis | Dos familias fijadas de antemano (nivel 2: H1 → H1c; nivel 1: HR), α = 0,05 cada una, sin corrección entre familias (declarado); el resto, exploratorio (FR-019, FR-025) |
| Factibilidad | Coste de seis configuraciones (unos 16,9 millones de *tokens* por pasada en SParC dev, `informe_paso4.md`, §7) | Estimación de coste y presupuesto con el modelo elegido (SC-008, E7) |

## Fuera del alcance y trabajo futuro

| Excluido | Motivo | Línea de trabajo futuro del artículo (`datos/v2/futuro_v2.csv`) |
|---|---|---|
| Reescritura de la pregunta y clasificación del discurso | FR-002 | Evaluar en multiturno los componentes con ganancias altas y poco uso, como el análisis del discurso |
| Enrutamiento algorítmico de uniones | FR-010 | Combinar el estado estructurado con la inferencia algorítmica de *joins* o la retroalimentación de ejecución |
| Aclaración con usuarios (reales o simulados); detección de ambigüedad propia | D-A2, FR-012 | Contrastar la detección de ambigüedad en estudios de validez alta |
| Planificación autónoma del agente y varias acciones SQL por turno | Autonomía declarada (D-A3) | — |
| BIRD-Interact Lite (sin SQL de referencia público) y DySQL-Bench (varias acciones por turno); bases que cambian entre turnos (DML/DDL) | FR-020, decisión O2 | — |
| CoSQL; conjuntos de datos en español o multilingües | FR-020 | *Benchmarks* compartidos entre generaciones; conjuntos conversacionales en español y multilingües |
| Entrenamiento o ajuste de modelos; varios modelos base | D-A1, SC-008 | Ablaciones con el mismo modelo base (se atiende con uno) |
| Selección de ejemplos por similitud estructural (Rose-SQL) | Segundo componente innovador | — |

## Alineación con la propuesta de tesis

**Borrador** para R6; la decisión elemento por elemento está en `tesis/00-justificacion/decision_v2.md`. Proyecto
inscrito: `latex/plan-tesis/secciones/02-descripcion.tex` (objetivos) y `latex/comun/metadatos.tex` (título).

**Objetivo general (borrador).** Diseñar, implementar y evaluar, sin entrenamiento, un agente conversacional de
*text-to-SQL* multiturno que mantiene un estado explícito del esquema entre turnos, y medir su efecto sobre la
exactitud con historial predicho, frente a la reimplementación de un referente publicado, al mismo agente sin estado y
al arrastre de un turno.

| OE (borrador) | Requisitos y criterios | OE inscrito relacionado | Propuesta |
|---|---|---|---|
| OE1. Construir el agente base sin estado, sustentado en la RSL, y compararlo con su referente | FR-001, FR-003, FR-007, FR-009 a FR-012, FR-021; SC-009 | OE1 (preprocesamiento lingüístico); OE4 (verificación y autorreparación) | OE1 inscrito: **reorientar** (el discurso queda fuera, FR-002). OE4 inscrito: **ajustar** a un reintento fijo, sin aporte (FR-011) |
| OE2. Diseñar el estado del esquema, sus transiciones y su uso en la vinculación y la edición | FR-004 a FR-006, FR-008, FR-023 | OE2 (grafo semántico de estado de doble capa) | **Ajustar**: estado del esquema en lugar de grafo de doble capa; se conservan las mutaciones deterministas; se retira la afirmación de coste acotado |
| — | FR-010 | OE3 (enrutamiento simbólico de *joins*) | **Retirar** (trabajo futuro) |
| OE3. Construir un arnés de evaluación multiturno reproducible | FR-013 a FR-017, FR-020, FR-024 a FR-026; SC-001 a SC-004b, SC-010, SC-011 | OE5 (evaluación empírica) | **Ajustar**: historial predicho, QM/IM/EX y coste; solo SParC; sin CoSQL ni esquemas empresariales (D-A2) |
| OE4. Contrastar H1, H1c y HR, y reportar H1b, H3 y E1 | FR-018, FR-019, FR-022, FR-025; SC-005 a SC-009 | OE5 | **Nuevo** (desglosado del OE5 inscrito) |
| — | FR-006 (D-A3) | Objetivo general («marco multiagente») y título («Marco multiagente con grafos…») | **Reorientar**: agente con herramientas y autonomía declarada; la coordinación entre agentes no es aporte; el título se modifica en R6 |
| — | FR-020 | Evaluación exploratoria en español (justificación práctica inscrita) | **Retirar**: trabajo futuro (decisión P1) |

## Assumptions

- **D-A1, D-A2, D-A3** (constitución, principio I; `tesis/00-justificacion/decisiones_autora.md`): sin GPU ni
  entrenamiento; sin usuarios reales ni datos empresariales; agente con herramientas, sin evidencia de eficacia del
  paradigma en la RSL (límite declarado).
- **Disponibilidad del *benchmark*:** SParC (*train* y dev, con SQL de referencia y bases SQLite) es público
  (`tesis/00-justificacion/datos/v2/paso4/descargas.json`); tiene esquemas pequeños (200 bases con 1.020 tablas, R00126,
  p. 5, tabla 1).
- **Disponibilidad del referente:** CoE-SQL (R00072) puede reimplementarse con el modelo base elegido.
- **Modelo base:** el artefacto no requiere acceso a las probabilidades del modelo (a diferencia de Rose-SQL, Anexo 2,
  §3); no es un criterio de elección.
- **Spec Kit:** esta especificación cubre el QUÉ y el POR QUÉ; el plan, las tareas y la implementación corresponden al
  Hito 2 (constitución, «Alcance de Spec Kit»).

## Glosario

- **QM / IM / EX**: proporción de preguntas con SQL exactamente igual al de referencia / de diálogos con todas sus
  preguntas exactas / de preguntas cuyo SQL devuelve el mismo resultado que el de referencia.
- **Historial predicho**: el agente recibe su propio SQL de los turnos anteriores, no el de referencia.
- **Estado explícito del esquema**: ver la sección «Definición del estado explícito del esquema».
- **Arrastre (B1)**: marcar en la entrada del vinculador los elementos del SQL anterior (tablas, columnas con rol,
  valores, uniones), sin memoria previa.
- **P / R**: piso (concatenación completa) / referente (reimplementación controlada de CoE-SQL).
- **H1, H1c, HR**: hipótesis confirmatorias en dos familias (nivel 2: H1 → H1c; nivel 1: HR); **H1b, H3, E1**: análisis
  exploratorios.
- **Efecto**: el intervalo de confianza del 95 % de la diferencia excluye 0 (criterio confirmatorio); **3 pp en IM**:
  umbral de interpretación de la estimación puntual.
- **S1–S4**: criterio de suficiencia de la evidencia de la RSL (ver «Convenciones»).
- **DSR (*Design Science Research*)**: investigación que construye y evalúa un artefacto para resolver un problema.
