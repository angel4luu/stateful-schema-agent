# Anexo 1 — Modelo conceptual por configuración

Anexo de `../spec.md` (sección «Modelo conceptual»). Vista conceptual de un turno, sin decisiones de tecnología (se
toman en `speckit-plan`, Hito 2). Los diagramas se generan con `analysis/src/tesis/diagramas_spec.py`; no se editan a
mano.

```
Leyenda:  ╔═╗  llamada al LLM (generativa, no determinista)
          ┌─┐  código determinista (herramienta o arnés)
          ┌┄┐  modelo de embeddings por API (sin generación; repetible con versión fija)
          [B1] / [B2, C] / [C]  paso propio de esas configuraciones (los demás son iguales en A, B1, B2 y C)
          entra: • dato (de n)   sale: • dato → n    n = número del paso; «de 0» = del benchmark
          Los números son comunes a A, B1, B2 y C; si falta uno, esa configuración no tiene ese paso.
```

## Configuraciones de referencia P y R (sin diagrama: no son agentes)

- **P — piso (concatenación completa, FR-024):** por turno, una sola llamada al LLM con todas las preguntas anteriores
  concatenadas, la pregunta actual y el esquema completo; genera el SQL directamente. Sin herramientas, sin edición,
  sin reintento ni aclaración. Solo en SParC.
- **R — referente (reimplementación controlada de CoE-SQL, FR-024):** el método de R00072 tal como se publica, con el
  modelo base de este trabajo en lugar de GPT-3.5-turbo-16k: ejemplos
  *few-shot* con cadenas de edición, predicción de la cadena de ediciones y del SQL a partir del SQL predicho anterior,
  sin vinculación explícita, sin herramientas y sin agente. Solo en SParC.

## Configuración A — composición base sin estado

FR-001, FR-003, FR-007, FR-009 a FR-012, FR-021.

```
 ┌──────────────────────────────────────────────────────────────┐
 │ 0. Entrada del turno t (benchmark; sin LLM)                  │
 │ sale:  • pregunta_t y últimas k preguntas (del diálogo del   │
 │          benchmark) → 2, 3, 5                                │
 │        • SQL_t-1 predicho (de 7 del turno t-1; vacío en t =  │
 │          1) → 3, 5                                           │
 │        • esquema y BD (del benchmark) → 2, 3a, 5             │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐
 ┆ 2. recuperar candidatos (embeddings)                         ┆
 ┆ entra: • pregunta_t (de 0)                                   ┆
 ┆        • esquema: tablas y columnas (de 0)                   ┆
 ┆ sale:  • tablas y columnas candidatas → 3                    ┆
 └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗       ┌────────────────────────────────┐
 ║ 3. vincular (prompting)                                      ║       │ 3a. explorar_esquema,          │
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║ ◄───► │     buscar_valores             │
 ║        • candidatas (de 2)                                   ║       │ entra: • llamada del LLM (de   │
 ║        • respuestas de las herramientas (de 3a)              ║       │          3)                    │
 ║ sale:  • elementos vinculados: tablas, columnas, valores → 5 ║       │        • BD (de 0)             │
 ╚══════════════════════════════════════════════════════════════╝       │ sale:  • descripción del       │
                                 │                                      │          esquema y valores de  │
                                 │                                      │          la BD → 3 (no al      │
                                 │                                      │          estado)               │
                                 │                                      └────────────────────────────────┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗
 ║ 5. editar: cadena de ediciones + SQL (o SQL directo)         ║
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║
 ║        • ejemplos few-shot con cadenas de edición (fijos, de ║
 ║          SParC train)                                        ║
 ║        • esquema completo (de 0)                             ║
 ║        • elementos vinculados (de 3)                         ║
 ║ sale:  • SQL candidato → 6                                   ║
 ╚══════════════════════════════════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐       ╔════════════════════════════════╗
 │ 6. ejecutar_sql                                              │       ║ 6a. corregir (1 reintento)     ║
 │ entra: • SQL candidato (de 5) o corregido (de 6a)            │       ║ entra: • SQL candidato y error ║
 │        • BD (de 0)                                           │ error► ║          (de 6)                ║
 │ sale:  • si hay error y no se ha reintentado: error → 6a     │       ║        • contexto de 5         ║
 │        • si no: SQL_t y su resultado → 7                     │ ◄──── ║ sale:  • SQL corregido → 6     ║
 └──────────────────────────────────────────────────────────────┘       ╚════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 7. registrar (arnés)                                         │
 │ entra: • SQL_t y su resultado (de 6)                         │
 │        • tokens y latencia de las llamadas al LLM (de 3, 5,  │
 │          6a)                                                 │
 │        • SQL de referencia (del benchmark; solo para las     │
 │          métricas, nunca entra al agente)                    │
 │ sale:  • SQL_t como historial predicho → 0 del turno t+1     │
 │        • QM / IM / EX, coste y registro de la ejecución →    │
 │          informe                                             │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼  turno t+1
```

## Configuración B1 — control: arrastre de un turno con los campos del estado

A + FR-022.

```
 ┌──────────────────────────────────────────────────────────────┐
 │ 0. Entrada del turno t (benchmark; sin LLM)                  │
 │ sale:  • pregunta_t y últimas k preguntas (del diálogo del   │
 │          benchmark) → 2, 3, 5                                │
 │        • SQL_t-1 predicho (de 7 del turno t-1; vacío en t =  │
 │          1) → 1, 3, 5                                        │
 │        • esquema y BD (del benchmark) → 1, 2, 3a, 5          │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 1. [B1] arrastrar de SQL_t-1 (sin memoria)                   │
 │ entra: • SQL_t-1 (de 0)                                      │
 │        • esquema (de 0)                                      │
 │ sale:  • tablas, columnas con rol, valores de filtro y       │
 │          uniones de SQL_t-1, marcados → 3                    │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐
 ┆ 2. recuperar candidatos (embeddings)                         ┆
 ┆ entra: • pregunta_t (de 0)                                   ┆
 ┆        • esquema: tablas y columnas (de 0)                   ┆
 ┆ sale:  • tablas y columnas candidatas → 3                    ┆
 └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗       ┌────────────────────────────────┐
 ║ 3. vincular (prompting)                                      ║       │ 3a. explorar_esquema,          │
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║ ◄───► │     buscar_valores             │
 ║        • candidatas (de 2)                                   ║       │ entra: • llamada del LLM (de   │
 ║        • [B1] elementos arrastrados (de 1)                   ║       │          3)                    │
 ║        • respuestas de las herramientas (de 3a)              ║       │        • BD (de 0)             │
 ║ sale:  • elementos vinculados: tablas, columnas, valores → 5 ║       │ sale:  • descripción del       │
 ╚══════════════════════════════════════════════════════════════╝       │          esquema y valores de  │
                                 │                                      │          la BD → 3 (no al      │
                                 │                                      │          estado)               │
                                 │                                      └────────────────────────────────┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗
 ║ 5. editar: cadena de ediciones + SQL (o SQL directo)         ║
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║
 ║        • ejemplos few-shot con cadenas de edición (fijos, de ║
 ║          SParC train)                                        ║
 ║        • esquema completo (de 0)                             ║
 ║        • elementos vinculados (de 3)                         ║
 ║ sale:  • SQL candidato → 6                                   ║
 ╚══════════════════════════════════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐       ╔════════════════════════════════╗
 │ 6. ejecutar_sql                                              │       ║ 6a. corregir (1 reintento)     ║
 │ entra: • SQL candidato (de 5) o corregido (de 6a)            │       ║ entra: • SQL candidato y error ║
 │        • BD (de 0)                                           │ error► ║          (de 6)                ║
 │ sale:  • si hay error y no se ha reintentado: error → 6a     │       ║        • contexto de 5         ║
 │        • si no: SQL_t y su resultado → 7                     │ ◄──── ║ sale:  • SQL corregido → 6     ║
 └──────────────────────────────────────────────────────────────┘       ╚════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 7. registrar (arnés)                                         │
 │ entra: • SQL_t y su resultado (de 6)                         │
 │        • tokens y latencia de las llamadas al LLM (de 3, 5,  │
 │          6a)                                                 │
 │        • SQL de referencia (del benchmark; solo para las     │
 │          métricas, nunca entra al agente)                    │
 │ sale:  • SQL_t como historial predicho → 0 del turno t+1     │
 │        • QM / IM / EX, coste y registro de la ejecución →    │
 │          informe                                             │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼  turno t+1
```

## Configuración B2 — estado con memoria, solo en la vinculación

A + FR-004 a FR-006, FR-008.

```
 ┌──────────────────────────────────────────────────────────────┐
 │ 0. Entrada del turno t (benchmark; sin LLM)                  │
 │ sale:  • pregunta_t y últimas k preguntas (del diálogo del   │
 │          benchmark) → 2, 3, 5                                │
 │        • SQL_t-1 predicho (de 7 del turno t-1; vacío en t =  │
 │          1) → 3, 5                                           │
 │        • esquema y BD (del benchmark) → 2, 3a, 5             │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 1. [B2, C] leer_estado                                       │
 │ entra: • ESTADO_t-1 (de 8 del turno t-1; vacío en t = 1)     │
 │ sale:  • subesquema activo: tablas, columnas con rol,        │
 │          valores, uniones, origen y edad → 3                 │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐
 ┆ 2. recuperar candidatos (embeddings)                         ┆
 ┆ entra: • pregunta_t (de 0)                                   ┆
 ┆        • esquema: tablas y columnas (de 0)                   ┆
 ┆ sale:  • tablas y columnas candidatas → 3                    ┆
 └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗       ┌────────────────────────────────┐
 ║ 3. vincular (prompting)                                      ║       │ 3a. explorar_esquema,          │
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║ ◄───► │     buscar_valores             │
 ║        • candidatas (de 2)                                   ║       │ entra: • llamada del LLM (de   │
 ║        • [B2, C] subesquema activo (de 1)                    ║       │          3)                    │
 ║        • respuestas de las herramientas (de 3a)              ║       │        • BD (de 0)             │
 ║ sale:  • elementos vinculados: tablas, columnas, valores → 5 ║       │ sale:  • descripción del       │
 ║        • [B2, C] qué elementos activos usa (conservar /      ║       │          esquema y valores de  │
 ║          añadir / retirar) → 7 (registro; no cambia el       ║       │          la BD → 3 (no al      │
 ║          estado)                                             ║       │          estado)               │
 ╚══════════════════════════════════════════════════════════════╝       └────────────────────────────────┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗
 ║ 5. editar: cadena de ediciones + SQL (o SQL directo)         ║
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║
 ║        • ejemplos few-shot con cadenas de edición (fijos, de ║
 ║          SParC train)                                        ║
 ║        • esquema completo (de 0)                             ║
 ║        • elementos vinculados (de 3)                         ║
 ║ sale:  • SQL candidato → 6                                   ║
 ╚══════════════════════════════════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐       ╔════════════════════════════════╗
 │ 6. ejecutar_sql                                              │       ║ 6a. corregir (1 reintento)     ║
 │ entra: • SQL candidato (de 5) o corregido (de 6a)            │       ║ entra: • SQL candidato y error ║
 │        • BD (de 0)                                           │ error► ║          (de 6)                ║
 │ sale:  • si hay error y no se ha reintentado: error → 6a     │       ║        • contexto de 5         ║
 │        • si no: SQL_t y su resultado → 7, 8                  │ ◄──── ║ sale:  • SQL corregido → 6     ║
 └──────────────────────────────────────────────────────────────┘       ╚════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐       ┌────────────────────────────────┐
 │ 7. registrar (arnés)                                         │       │ 8. [B2, C] actualizar_estado   │
 │ entra: • SQL_t y su resultado (de 6)                         │       │ entra: • SQL_t (de 6), única   │
 │        • tokens y latencia de las llamadas al LLM (de 3, 5,  │       │          fuente del estado     │
 │          6a)                                                 │       │        • ESTADO_t-1 (de 1)     │
 │        • [B2, C] uso de elementos activos (de 3) y traza de  │       │ sale:  • ESTADO_t (reglas de   │
 │          transición (de 8)                                   │       │          transición) → 1 del   │
 │        • SQL de referencia (del benchmark; solo para las     │       │          turno t+1             │
 │          métricas, nunca entra al agente)                    │       │        • traza de transición → │
 │ sale:  • SQL_t como historial predicho → 0 del turno t+1     │       │          7                     │
 │        • QM / IM / EX, coste y registro de la ejecución →    │       └────────────────────────────────┘
 │          informe                                             │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼  turno t+1
```

## Configuración C — propuesta: estado con memoria que también restringe la edición

A + FR-004 a FR-006, FR-008, FR-023.

```
 ┌──────────────────────────────────────────────────────────────┐
 │ 0. Entrada del turno t (benchmark; sin LLM)                  │
 │ sale:  • pregunta_t y últimas k preguntas (del diálogo del   │
 │          benchmark) → 2, 3, 5                                │
 │        • SQL_t-1 predicho (de 7 del turno t-1; vacío en t =  │
 │          1) → 3, 5                                           │
 │        • esquema y BD (del benchmark) → 2, 3a, 4, 5          │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 1. [B2, C] leer_estado                                       │
 │ entra: • ESTADO_t-1 (de 8 del turno t-1; vacío en t = 1)     │
 │ sale:  • subesquema activo: tablas, columnas con rol,        │
 │          valores, uniones, origen y edad → 3, 4              │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ┌┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐
 ┆ 2. recuperar candidatos (embeddings)                         ┆
 ┆ entra: • pregunta_t (de 0)                                   ┆
 ┆        • esquema: tablas y columnas (de 0)                   ┆
 ┆ sale:  • tablas y columnas candidatas → 3, 4                 ┆
 └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗       ┌────────────────────────────────┐
 ║ 3. vincular (prompting)                                      ║       │ 3a. explorar_esquema,          │
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║ ◄───► │     buscar_valores             │
 ║        • candidatas (de 2)                                   ║       │ entra: • llamada del LLM (de   │
 ║        • [B2, C] subesquema activo (de 1)                    ║       │          3)                    │
 ║        • respuestas de las herramientas (de 3a)              ║       │        • BD (de 0)             │
 ║ sale:  • elementos vinculados: tablas, columnas, valores → 4 ║       │ sale:  • descripción del       │
 ║        • [B2, C] qué elementos activos usa (conservar /      ║       │          esquema y valores de  │
 ║          añadir / retirar) → 7 (registro; no cambia el       ║       │          la BD → 3 (no al      │
 ║          estado)                                             ║       │          estado)               │
 ╚══════════════════════════════════════════════════════════════╝       └────────────────────────────────┘
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 4. [C] restringir el subesquema                              │
 │ entra: • elementos vinculados (de 3)                         │
 │        • subesquema activo (de 1)                            │
 │        • candidatos por embeddings (de 2)                    │
 │        • claves foráneas del esquema (de 0)                  │
 │ sale:  • subesquema restringido: estado + vinculados +       │
 │          candidatos + vecinos por clave foránea → 5          │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
 ╔══════════════════════════════════════════════════════════════╗
 ║ 5. editar: cadena de ediciones + SQL (o SQL directo)         ║
 ║ entra: • pregunta_t, últimas k preguntas, SQL_t-1 (de 0)     ║
 ║        • ejemplos few-shot con cadenas de edición (fijos, de ║
 ║          SParC train)                                        ║
 ║        • [C] subesquema restringido (de 4), en lugar del     ║
 ║          esquema completo                                    ║
 ║ sale:  • SQL candidato → 6                                   ║
 ╚══════════════════════════════════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐       ╔════════════════════════════════╗
 │ 6. ejecutar_sql                                              │       ║ 6a. corregir (1 reintento)     ║
 │ entra: • SQL candidato (de 5) o corregido (de 6a)            │       ║ entra: • SQL candidato y error ║
 │        • BD (de 0)                                           │ error► ║          (de 6)                ║
 │ sale:  • si hay error y no se ha reintentado: error → 6a     │       ║        • contexto de 5         ║
 │        • si no: SQL_t y su resultado → 7, 8                  │ ◄──── ║ sale:  • SQL corregido → 6     ║
 └──────────────────────────────────────────────────────────────┘       ╚════════════════════════════════╝
                                 │
                                 ▼
 ┌──────────────────────────────────────────────────────────────┐       ┌────────────────────────────────┐
 │ 7. registrar (arnés)                                         │       │ 8. [B2, C] actualizar_estado   │
 │ entra: • SQL_t y su resultado (de 6)                         │       │ entra: • SQL_t (de 6), única   │
 │        • tokens y latencia de las llamadas al LLM (de 3, 5,  │       │          fuente del estado     │
 │          6a)                                                 │       │        • ESTADO_t-1 (de 1)     │
 │        • [B2, C] uso de elementos activos (de 3) y traza de  │       │ sale:  • ESTADO_t (reglas de   │
 │          transición (de 8)                                   │       │          transición) → 1 del   │
 │        • SQL de referencia (del benchmark; solo para las     │       │          turno t+1             │
 │          métricas, nunca entra al agente)                    │       │        • traza de transición → │
 │ sale:  • SQL_t como historial predicho → 0 del turno t+1     │       │          7                     │
 │        • QM / IM / EX, coste y registro de la ejecución →    │       └────────────────────────────────┘
 │          informe                                             │
 └──────────────────────────────────────────────────────────────┘
                                 │
                                 ▼  turno t+1
```
