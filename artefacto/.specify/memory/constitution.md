<!--
Sync Impact Report
- Versión: 3.0.0 → 3.1.0 (MINOR, 2026-12-02, aprobada por la autora): los commits se agrupan por unidad con sentido
  propio (documento de Spec Kit, fase o historia de usuario, lote de ejecuciones, cierre de sprint), no por tarea;
  alineada con `CLAUDE.md`
- Versión: 2.1.0 → 3.0.0 (MAJOR, 2026-12-02, aprobada por la autora; replanificación de S4–S8 en `PLAN_FASES.md`):
  principio IV redefinido sin B1 ni B2 (ablación A frente a C, con el estado medido también en esquemas ampliados);
  principio III con las métricas de SParC ampliado y del conjunto exploratorio en lugar de BIRD-Interact Lite;
  «Datos y licencias» admite un conjunto público sin licencia declarada solo como exploratorio, con cifras agregadas y
  sin redistribuir datos (EHR-SeqSQL)
- Versión: 2.0.0 → 2.1.0 (MINOR, 2026-11-25, aprobada por la autora): regla de commits del Hito 2 (un commit por
  tarea de Spec Kit en `artefacto/`; documentos vivos en el commit que cierra cada paso o sprint), alineada con
  `CLAUDE.md`
- Versión: 1.0.1 → 2.0.0 (MAJOR, 2026-10-21, aprobada por la autora, decisión D8 de `decisiones_iter1.md`):
  principio IV redefinido con la comparación P, R, A, B1, B2, C (D1); principio II admite tipos mixtos con partes
  declaradas, el tipo «Diseño de evaluación» y, para soportes basados en brechas o indicadores, el veredicto por la base
  de la brecha o el indicador en lugar de S1–S4
- Anterior: 1.0.0 → 1.0.1 (PATCH, 2026-10-21, aprobada por la autora): el principio V admite también
  `bib/estudios_incluidos.bib` para los estudios del corpus (aclaración; no cambia el sentido)
- Historial: plantilla (sin versión) → 1.0.0 (adopción inicial)
- Principios: [PRINCIPLE_1..5] → I. Restricciones de diseño de la autora; II. Trazabilidad a la evidencia de
  la RSL; III. Evaluación reproducible del multiturno; IV. Ninguna afirmación de eficacia sin ablación;
  V. Integridad de cifras y citas
- Secciones añadidas: «Restricciones adicionales y alcance»; «Flujo de trabajo y puertas de calidad»
- Secciones eliminadas: ninguna
- Plantillas: spec-template.md, plan-template.md, tasks-template.md y checklist-template.md no se modifican;
  leen esta constitución en tiempo de ejecución (puerta «Constitution Check» del plan en el Hito 2)
- TODO diferidos: ninguno
-->

# Constitución del artefacto de la tesis (agente conversacional con estado del esquema)

Esta constitución gobierna la especificación y, en el Hito 2, el plan, las tareas y la implementación del artefacto de la
tesis *Stateful Schema Grounding in Multi-Turn NLIDBs (Conversational Text-to-SQL)*. Las rutas se dan respecto a la raíz
del repositorio (la carpeta que contiene `artefacto/`).

## Core Principles

### I. Restricciones de diseño de la autora (NO NEGOCIABLE)

El artefacto cumple las decisiones permanentes de `tesis/00-justificacion/decisiones_autora.md`:

- **D-A1 — Sin GPU y sin entrenamiento.** Solo se usan modelos accesibles por API (*prompting*, *embeddings*) y
  componentes deterministas. Se prohíbe todo requisito que implique entrenar o ajustar un modelo.
- **D-A2 — Sin usuarios reales ni datos empresariales.** La evaluación usa solo *benchmarks* públicos. Si una técnica
  requiere un usuario, este se simula con un LLM o con el protocolo del propio *benchmark*, y se declara como tal.
- **D-A3 — Arquitectura de agentes.** Un agente LLM orquesta el turno y actúa mediante herramientas; los componentes
  deterministas (estado, analizador SQL, ejecución, registro) se exponen como herramientas con una interfaz común. Si
  hay varios agentes, cada uno tiene una función delimitada y la coordinación entre agentes no se presenta como aporte.

Cada decisión se cita con su límite declarado: ninguna se presenta como evidencia de eficacia.

**Razón:** son restricciones de factibilidad y de diseño fijadas por la autora antes de elegir la propuesta; un
requisito que las viole no es ejecutable dentro de la tesis.

### II. Trazabilidad a la evidencia de la RSL

Todo requisito funcional, criterio de éxito o decisión de diseño de la especificación lleva uno de estos tipos; si
combina dos, se declara qué parte corresponde a cada uno (p. ej., «Innovador (reglas) + Ingeniería (analizador)»):

- **Soporte RSL:** se adopta porque la RSL lo sustenta; no es aporte. Debe citar el estudio (ID `Rxxxxx` y clave
  BibTeX) o la clase del artículo, la cifra con su fuente (*script* o tabla) y el veredicto de suficiencia S1–S4:
  - S1: lectura «consenso» u «oportunidad» (efecto ≥ el corte del brazo multiturno del artículo);
  - S2: confianza alta o moderada;
  - S3: al menos 3 estudios con efecto;
  - S4: dirección positiva en la era LLM, si hay datos de era.

  Si falla algún criterio, se declara **apoyo parcial** y se indica qué lo compensa (p. ej., que la ablación lo mide).
  Cuando el soporte no procede de una clase con efecto sino de una brecha o de un indicador de la RSL, el veredicto es
  la base de la brecha («declarada», «codificación», «rareza») o el indicador con su cifra, no S1–S4.
- **Innovador:** lo que la tesis propone y pone a prueba; no se presume eficaz y debe tener una prueba asignada en la
  ablación (principio IV).
- **Ingeniería:** decisión técnica necesaria, sin pretensión de evidencia.
- **Decisión:** aplicación de D-A1–D-A3.
- **Diseño de evaluación:** regla del arnés o del diseño experimental (configuraciones, hipótesis, regla de decisión);
  se justifica por los principios III y IV y, si procede, por una brecha.

Un requisito sin tipo, o de soporte sin cifra ni veredicto, es un defecto de severidad alta en la *checklist* de
trazabilidad. Las afirmaciones sobre un estudio concreto proceden de su resumen de extracción o de su texto completo,
con página o sección.

**Razón:** el objetivo de la Fase 14 es una propuesta sustentada en la RSL; separar lo sustentado de lo propuesto
evita presentar una hipótesis como hallazgo.

### III. Evaluación reproducible del multiturno

Toda evaluación del artefacto cumple, en todas las configuraciones comparadas:

- **Historial predicho:** el SQL predicho del turno t alimenta el turno t + 1; nunca se usa el SQL de referencia como
  historial (si se reporta como cota, se etiqueta aparte).
- **Resultados por turno** (curva de degradación) además de los agregados.
- **Métricas:** en SParC, original o con el esquema ampliado con tablas de distracción, QM e IM por coincidencia
  exacta y EX por ejecución, con el mismo SQL de referencia; en un conjunto exploratorio, EX y las métricas de su
  protocolo que puedan calcularse.
- **Coste:** *tokens* de entrada y salida, latencia y USD por turno y por configuración.
- **Registro:** modelo, versión, fecha, parámetros de decodificación y semilla de cada ejecución; la posible
  contaminación de los *benchmarks* se declara como limitación.
- **Hipótesis fijadas antes de ejecutar** (p. ej., H1–H3 de la especificación) y no modificadas a la vista de los
  resultados; todo análisis posterior se etiqueta como *post hoc*.

**Razón:** estas prácticas responden a las brechas de evaluación de base «declarada» de la RSL (historial predicho,
métricas por interacción, coste, versión del modelo) y hacen comparables los resultados con las eras pre-LLM y LLM.

### IV. Ninguna afirmación de eficacia sin ablación

Ningún componente se declara eficaz si no se compara, con el mismo modelo base, la misma versión y los mismos datos,
frente a la configuración que no lo tiene. La ablación mínima es:

- **A:** agente sin estado (historial acotado + SQL previo como base de edición + vinculación sin entrenamiento +
  ejecución y corrección);
- **C:** A + estado explícito del esquema con memoria de varios turnos, que restringe el esquema que recibe el agente.

A → C aísla el estado como un todo, y se mide con el esquema original y con esquemas ampliados con tablas de
distracción, donde la eficiencia (*tokens* de entrada por turno con exactitud no inferior) es la medida principal. Las
partes del estado (memoria, restricción) no se atribuyen por separado en la evaluación final; los contrastes de las
pruebas de concepto (B1-min, B2-min) se citan solo como exploratorios. Las configuraciones de referencia P (piso) y R
(reimplementación controlada de un sistema publicado) no son ablaciones y no se usan para atribuir efectos a
componentes propios; el flujo agéntico (A frente a su versión de una llamada) se informa como resultado exploratorio.

Los componentes fijos en todas las configuraciones (p. ej., el reintento ante error de ejecución) no se reivindican
como aporte. Un resultado nulo o negativo se reporta como resultado, no se omite.

**Razón:** en la RSL faltan ablaciones con el mismo modelo base; sin ellas no puede atribuirse una mejora al
componente innovador.

### V. Integridad de cifras y citas

- Toda cifra de la especificación, la propuesta o la tesis (conteos, porcentajes, efectos, métricas) procede de la
  salida de un *script* versionado (`analysis/`) o de una herramienta; nunca se escribe a mano.
- Toda cita existe en `bib/referencias.bib` o, para los estudios del corpus de la RSL, en `bib/estudios_incluidos.bib`
  (clave verificada en `bib/claves_estudios.csv`), y está verificada (DOI, DBLP u OpenAlex); no se inventan ni se
  suponen referencias. Las cifras del artículo de la RSL se citan tal como aparecen en él.
- Las afirmaciones de `00-contexto/TS Blueprints.md` no son evidencia hasta verificarse en la fuente.

**Razón:** son las reglas de integridad del repositorio; garantizan que la propuesta sea auditable frente a la RSL.

## Restricciones adicionales y alcance

- **Alcance de Spec Kit en la Fase 14:** solo `speckit-specify`, `speckit-clarify` y `speckit-checklist` (hasta
  `spec.md`). `speckit-plan`, `speckit-tasks`, `speckit-analyze` y `speckit-implement` pertenecen al Hito 2 y parten de
  la especificación aprobada.
- **Idioma:** la especificación, las *checklists* y todo entregable se redactan en español, en estilo impersonal; los
  términos técnicos en inglés van en cursiva en su primer uso; el código y sus identificadores, en inglés.
- **Datos y licencias:** solo *benchmarks* públicos con licencia que permita su uso; no se versionan PDF de artículos
  ni datos con restricciones de redistribución. Un conjunto público sin licencia declarada solo puede usarse como
  exploratorio, sin veredicto, fuera del repositorio y publicando solo cifras agregadas, y se declara como limitación.
- **Dependencias:** proveedores de LLM accesibles por API, con el coste estimado antes de cada ejecución completa.
- **Sin ramas por *feature*:** no se usa la extensión git de Spec Kit; el historial se lleva en la rama principal.

## Flujo de trabajo y puertas de calidad

- **Modo manual:** cada paso se explica, se ejecuta tras la aprobación explícita de la autora y se cierra con su
  confirmación. Las decisiones finales (requisitos, aclaraciones, alcance) son de la autora.
- **Puerta de la especificación:** una especificación solo se aprueba si la *checklist* de trazabilidad (principio II)
  no tiene elementos abiertos de severidad alta y las objeciones de la crítica están resueltas o declaradas como
  limitaciones.
- **Registro:** cada paso, decisión y coste de modelo se anota en `PLAN_FASES.md` (en español) y en el *handoff*
  vigente.
- **Commits:** uno por unidad con sentido propio, al cerrarse: cada documento de Spec Kit aprobado (especificación,
  plan, tareas, análisis), cada fase o historia de usuario de `tasks.md` (pruebas e implementación juntas, con las
  pruebas en verde), cada lote de ejecuciones con gasto y sus resúmenes, y el cierre del sprint. Los documentos vivos
  (`PLAN_FASES.md`, `README.md`, `latex/tesis/`) se actualizan en ese mismo commit.

## Governance

Esta constitución prevalece sobre cualquier otra práctica del artefacto; ante un conflicto con la especificación, se
corrige la especificación o se enmienda la constitución, nunca se ignora.

- **Enmiendas:** solo la autora las aprueba. Cada enmienda actualiza el informe de impacto, la versión y la fecha, y se
  anota en `PLAN_FASES.md`.
- **Versionado semántico:** MAJOR si se elimina o redefine un principio; MINOR si se añade un principio o una sección,
  o se amplía materialmente una regla; PATCH si se aclara la redacción sin cambiar su sentido.
- **Revisión de cumplimiento:** toda especificación y, en el Hito 2, todo plan («Constitution Check») se revisa contra
  los principios I–V antes de aprobarse.

**Version**: 3.1.0 | **Ratified**: 2026-10-21 | **Last Amended**: 2026-12-02
