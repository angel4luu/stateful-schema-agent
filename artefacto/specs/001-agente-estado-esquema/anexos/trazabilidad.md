# Anexo 2 — Trazabilidad, fuentes por configuración y novedad

Anexo de `../spec.md`. Reúne el detalle que justifica cada requisito (constitución, principio II). Las cifras de las
clases están en el texto de cada FR y no se repiten aquí. Las afirmaciones sobre estudios se comprobaron contra sus
textos completos (`slr/texto_completo/texto/<ID>.txt`; para R00370, el PDF completo, porque el texto de cribado es un
extracto) en `../verificacion_afirmaciones.md` (R4a, a2); las correcciones de esa comprobación ya están aplicadas. Las
claves BibTeX están en `bib/referencias.bib` o `bib/estudios_incluidos.bib` (verificadas por DOI en
`bib/claves_estudios.csv`).

## 1. Matriz de trazabilidad por requisito

«Fijo» = activo en A, B1, B2 y C (no se mide como aporte).

| ID | Pilar | Tipo | Evidencia (clase / estudio) | Veredicto S1–S4 | Prueba |
|---|---|---|---|---|---|
| FR-001 | PI1 | Soporte RSL | «Gestión del historial y la memoria»; R00435 | ✓ (clase); apoyo parcial para la ventana k (D10) | Fijo |
| FR-002 | PI1 | Ingeniería (alcance) | «Reescritura», «Análisis del discurso» (descarte) | — | — |
| FR-003 | PI2 | Soporte RSL | «SQL / resultados previos»; R00072 | ✓ | Fijo; HR |
| FR-004 | PI2 | Innovador | Precedentes con entrenamiento R01029, R00096, R00042; sin entrenamiento, R00033 | — (clase «Grafo / estado» de efecto modesto) | C frente a A (H1); B2 frente a B1 (H1b, exploratoria) |
| FR-005 | PI2 | Innovador (reglas) + Ingeniería (analizador) | Precedente con entrenamiento R01029 | — | SC-004, SC-011; H1, H1c |
| FR-006 | PI2 | Decisión (D-A3) | `decisiones_autora.md` | — | — |
| FR-007 | PI3 | Soporte RSL (vinculación explícita) + Ingeniería (*embeddings*) | «Módulo de vinculación explícita»; R00086 | ✓ (clase); *embeddings* sin soporte por tipo (D10) | Fijo; HR |
| FR-008 | PI3 | Innovador | Idea con entrenamiento: R00042 | — | H1; H1b (exploratoria) |
| FR-009 | PI3 | Soporte RSL (parcial) | «Enriquecimiento del esquema y del contenido»; R00370 | Parcial (falla S1) | Fijo |
| FR-010 | PI3 | Ingeniería (práctica) | Inferencia de *joins* implícita | — | Fijo |
| FR-011 | PI4 | Ingeniería (robustez) | «Autocorrección / retroalimentación de ejecución» | No es aporte (falla S1) | Fijo |
| FR-012 | PI4 | Decisión (D-A2) | `decisiones_autora.md`; decisión O2 | — | Fijo |
| FR-013 | PI5 | Soporte RSL (brecha 2) | Indicador de historial | Brecha «declarada» | SC-001 |
| FR-014 | PI5 | Soporte RSL (brecha 2) | Indicador de resultados por turno | Brecha «declarada» | SC-002 |
| FR-015 | PI5 | Soporte RSL (brecha 1) | Indicador de métricas por interacción; IM principal (E2) | Brecha «declarada» | SC-002 |
| FR-016 | PI5 | Soporte RSL (coste) | Indicadores de coste | Indicador | SC-003, SC-007 |
| FR-017 | PI5 | Soporte RSL (brecha 5) | Indicadores de contaminación y versión | Brecha «declarada» | SC-003 |
| FR-018 | PI5 | Diseño de evaluación | Principio IV; línea de trabajo futuro | — | SC-004b |
| FR-019 | PI5 | Diseño de evaluación | Principio III; decisiones D4, E2, F1 y F3; `informe_paso4.md` §6 | — | SC-005, SC-005c, SC-009 |
| FR-020 | — | Ingeniería (elección) | Brecha 3; decisión O2 (BIRD-Interact sin SQL de referencia público) | Brecha «declarada» | SC-002 |
| FR-021 | PI2 | Soporte RSL (referente de FR-003) | R00072 | Hereda el de FR-003 | Fijo |
| FR-022 | PI2 | Ingeniería (control experimental) | Ideas con entrenamiento: R00042, R01029; mismos campos que el estado (D1) | No es aporte | Referencia de H1b |
| FR-023 | PI2 × PI3 | Innovador | Motivación: coste de contexto creciente; borrador R2, §3; candidatos incluidos (D7) | — | C frente a B2 (H1c); C frente a A (H1); H3 (exploratoria) |
| FR-024 | PI5 | Diseño de evaluación | P: clase «Concatenación / historial»; R: R00072 | — | SC-002 (P); HR, SC-010 (R) |
| FR-025 | PI5 | Diseño de evaluación | Decisiones D3, E1 y E3; `informe_paso4.md` §1–§2, §7 | — | SC-005b, SC-006, SC-007 (exploratorios) |
| FR-026 | PI5 | Diseño de evaluación | Brecha 3 (comparación entre eras) | — | — |
| SC-009 (HR) | — | Innovador (composición) | Hueco: ningún estudio multiturno de agentes sin entrenamiento en SParC/CoSQL | — | A frente a R, SParC |
| SC-005 (H1) | — | Innovador | — | — | C frente a A, SParC |
| SC-005b (H1b, exploratoria) | — | Innovador | — | — | B2 frente a B1, SParC (memoria); descriptivo |
| SC-005c (H1c) | — | Innovador | — | — | C frente a B2, SParC (restricción de la edición) |
| SC-007 (H3, exploratoria) | — | Innovador | — | — | C frente a A, *tokens*; descriptivo |

## 2. Fuentes por configuración

### P — piso: concatenación completa del historial

| Componente | Fuente | Qué se toma | Adaptación |
|---|---|---|---|
| Concatenar todas las preguntas anteriores (FR-024) | Clase «Concatenación / historial» (`datos/v2/clases_v2.csv`): la clase más usada del pilar de restauración del contexto (PI1) en multiturno, con efecto modesto | La práctica común, sin selección ni edición | Una llamada al LLM por turno; solo SParC; descriptiva |

### R — referente: reimplementación controlada de CoE-SQL

| Componente | Fuente | Qué se toma | Adaptación |
|---|---|---|---|
| Método completo (FR-024) | R00072 CoE-SQL (Zhang2024CoESQL) | Cadena de ediciones sobre el SQL predicho anterior (§3.1–3.5, pp. 3–4); ejemplos *few-shot* aleatorios de *train* (§3.3, p. 3) | El modelo base de este trabajo en lugar de GPT-3.5-turbo-16k (R00072, p. 4): reimplementación controlada (D6), con tolerancia frente a las cifras publicadas fijada antes de ejecutar (SC-010) |

### A — composición base sin estado

| Componente | Fuente | Qué se toma | Adaptación |
|---|---|---|---|
| SQL previo como base de edición (FR-003) | R00072 CoE-SQL | 14 reglas unitarias de edición (§3.2, p. 3); en inferencia, el LLM predice la cadena de ediciones comparando la pregunta actual con la anterior (§3.5, p. 4) | Paso del agente (D-A3) con SQL_t-1 **predicho** |
| Ejemplos *few-shot* con cadenas de edición (FR-021) | R00072 CoE-SQL | Cadenas extraídas con un algoritmo determinista de comparación de árboles sintácticos (§3.3, pp. 3–4) | Ejemplos fijos de SParC *train*, iguales en A, B1, B2 y C |
| Historial acotado (FR-001) | R00435 (Tummalapenta2026Memory) | Una ventana corta de turnos da la mayor ganancia (p. 10, tabla 6) | k se elige en el piloto entre {1, 2, 3, todas} (inicio k = 2); apoyo parcial (un estudio) |
| Vinculación sin entrenamiento (FR-007) | R00086 ACT-SQL (Zhang2023ACTSQL) | Vinculación paso a paso por *prompting* (§3.3, pp. 4–5) | Precedida por recuperación por *embeddings* (combinación de ingeniería) |
| Exploración del esquema y búsqueda de valores (FR-009) | R00370 (Lee2025Conversation) | «Value Linking Errors» son la mayor categoría de fallos consistentes (51,9 %, p. 9) | Herramientas del agente |
| Ejecución con un reintento (FR-011) | R00373 (Huo2025BIRDINTERACT) | Una sola oportunidad de depuración por subtarea (p. 5) | Fijo en A, B1, B2 y C; no es aporte |

### B1 — control: arrastre de un turno con los campos del estado

| Componente | Fuente | Qué se toma | Adaptación |
|---|---|---|---|
| Marcar los elementos del turno anterior (FR-022) | R00042 Track-SQL (Chen2025TrackSQL) | Recupera las columnas extraídas en el turno anterior de un almacén del historial y las marca con `[SN]` en la entrada del turno actual (§2.2, p. 3); extractor entrenado | Marcas en el *prompt* del vinculador, sin entrenamiento |
| Estado derivado solo del último SQL predicho (FR-022) | R01029 ISTSQL (Wang2021Tracking) | Los *schema-states* se nombran por columna y toman como valores las palabras clave SQL (el rol) del último SQL predicho (p. 2); las columnas ausentes pasan a «NONE_S» (p. 4): memoria de un turno | Extracción determinista desde SQL_t-1, sin codificación neuronal, **con los mismos campos que el estado** (tablas, columnas con rol, valores y uniones), que las fuentes no guardan completos (D1) |

### B2 — estado con memoria, solo en la vinculación

| Componente | Fuente o precedente | Qué se toma | Qué es nuevo |
|---|---|---|---|
| Actualización desde el SQL ejecutado (FR-005) | R01029 ISTSQL | Actualizadores deterministas que extraen los valores del último SQL predicho (pp. 2 y 4) | Memoria de varios turnos con edad, retirada y reinicio; valores y uniones; sin entrenamiento; solo el SQL ejecutado alimenta el estado (D2) |
| Estado del esquema como objetivo de modelado | R00096 STAR (Cai2022STAR) | Seguimiento del estado del esquema como objetivo de preentrenamiento (`novedad_estado_esquema.md`) | El estado es un objeto en inferencia, no una señal de entrenamiento |
| Estado estructural sin entrenamiento (diferenciación) | R00033 Rose-SQL (Zhou2026RoseSQL) | *Role-State*: vector binario de 10 roles estructurales del SQL (§2.2, p. 3), usado para recuperar transiciones isomorfas de *train* (p. 4) | El estado es el **subesquema** activo y alimenta la vinculación (y en C la edición), no la selección de ejemplos |
| Motivación del estado | R00370 | Entre los fallos inconsistentes, «SQL Generation Issues» (75,0 %): el agente omite restricciones de turnos anteriores; los autores proponen una «explicit query state representation» como trabajo futuro (p. 9) | Motiva, no prueba eficacia |

### C — propuesta completa (B2 + restricción de la edición)

| Componente | Fuente o precedente | Qué se toma | Qué es nuevo |
|---|---|---|---|
| Restricción de la edición (FR-023) | Hipótesis propia (borrador R2, §3); motivación: coste de contexto creciente (36 de 72) | — | La edición recibe solo el subesquema restringido (estado + vinculados + candidatos por *embeddings* + vecinos por clave foránea, D7) |

## 3. Diferenciación detallada con Rose-SQL (R00033)

El precedente sin entrenamiento más cercano al nivel 2. Fuente: texto completo (pp. 1–5). Resumen y novedad general en
`../spec.md`, «Antecedentes y trabajos más cercanos».

| Dimensión | Rose-SQL | Estado del esquema (C) |
|---|---|---|
| Qué registra | Qué estructuras usa el SQL: vector binario de 10 roles (selección, unión, condición, orden, agrupación, `UNION`, `EXCEPT`, `INTERSECT`, `IN`, `NOT IN`) (§2.2, p. 3) | Qué elementos del esquema están activos: tablas, columnas con rol, valores de filtro, uniones |
| Quién lo produce | El LLM lo infiere en cada turno como plan intermedio antes del SQL (§2.5, p. 5) | Reglas deterministas sobre el SQL predicho |
| Memoria | Se recalcula por turno; el pasado se usa para recuperar ejemplos de *train* con transiciones isomorfas (p. 4) | Persiste entre turnos, con edad, retirada y reinicio |
| Para qué sirve | Elegir ejemplos y guiar la estructura del SQL | Guiar la vinculación y restringir la edición |
| Qué necesita | Perplejidades del modelo para puntuar la dependencia de cada turno (§2.3, p. 3) y un conjunto de *train* con *Role-States* precalculados | Un analizador de SQL |
| Modelos | Modelos de razonamiento pequeños y abiertos (serie Qwen3) (p. 5) | Modelo por API (D-A1) |
| ¿Efecto aislable? | Difícil: varios componentes acoplados (cuatro en su ablación acumulativa, p. 7, tablas 2–3) | Sí: un componente sustituible (B1 frente a B2, B2 frente a C, A frente a C) |

**Por qué no se acerca la propuesta a Rose-SQL.** (1) El problema que motiva el nivel 2 (R00370, p. 9) es perder *qué*
se pidió (en el ejemplo del texto, una restricción de diagnóstico); un vector de roles registra que hay una condición, no cuál, y no restituiría
el filtro perdido. (2) La puntuación por perplejidades exige probabilidades del modelo que no todos los modelos por API
exponen (se comprueba al elegir el modelo base). (3) Un estado inferido por el LLM no es reproducible ni trazable
(SC-004). (4) Copiar sus componentes acoplados impediría atribuir el efecto (principio IV). (5) Sin código público, una
reimplementación no sería fiel, por lo que tampoco sirve como referente R (§4). La selección de ejemplos por similitud
estructural queda como trabajo futuro: sería un segundo componente innovador.

## 4. Selección del referente R

Fuente: `tesis/00-justificacion/datos/v2/evidencia_niveles.json` (`analysis/src/tesis/evidencia_niveles.py`), sobre los
campos de extracción de la RSL (`requiere_entrenamiento`, `historial_eval`, `codigo_disponible`) y los *benchmarks* de
`slr/extraccion/resultados_taxonomia.csv`.

| Filtro (acumulativo) | Estudios | Cuáles |
|---|---|---|
| Multiturno que superan el umbral de calidad | 72 | — |
| Sin entrenamiento (D-A1) | 21 | — |
| Evaluados en SParC (*benchmark* principal) | 6 | R00029, R00033, R00068, R00072, R00086, R00292 |
| Con historial predicho (comparación justa, FR-013) | 2 | R00072, R00292 |
| Con código completo (reimplementación posible) | **1** | **R00072 CoE-SQL** |

Casi candidatos sin entrenamiento (cumplen tres de los cuatro criterios; otros cuatro los cumplen salvo el de no
requerir entrenamiento: R00117, R00120, R00981, R01029): R00292 (Liu2023Comprehensive), sin código completo; R00068 (tipo de historial no
declarado) y R00086 (ACT-SQL, evalúa solo con preguntas); R00019, R00370, R00482 y R00491, no evaluados en SParC. Rose-SQL (R00033)
no declara el tipo de historial y no publica código.

## 5. Novedad de la composición de A (nivel 1)

Misma fuente. Ingredientes de A: sin entrenamiento; SQL previo como base de edición (`pi2_representacion` =
`SQL_PREVIO_EDICION`); vinculación explícita (`pi3_tecnica_linking` distinto de `NINGUNA_EXPLICITA`/`NR`); paradigma de
agentes (principal o secundario).

| Combinación | Estudios multiturno (de 72) |
|---|---|
| Los cuatro ingredientes | **0** |
| Tres de cuatro | 2: R00370 (Lee2025Conversation) y R00524 (Guo2025Evaluating); les falta la edición del SQL previo |
| SQL previo como base de edición + agentes | 0 |
| Sin entrenamiento + SQL previo como base de edición | 2: R00072 (CoE-SQL) y R00908 (Menon2025FISQL) |
| Sin entrenamiento + agentes | 5: R00019, R00370, R00373, R00482, R00524 |

**Auditoría manual** (`tesis/00-justificacion/datos/v2/auditoria_composicion_A.md`, Sonnet sobre los textos completos de
los 22 estudios con al menos dos ingredientes): ninguno con los cuatro ni con tres; los más próximos (R00524, R00222,
R00370, R00148) tienen dos y un tercero dudoso; 4 discrepancias de criterio con la extracción y ninguna de hecho.

**Lectura.** En los campos codificados de la RSL, ningún estudio combina los ingredientes de A (D11); la composición es nueva como combinación, aunque
cada componente sea conocido. Límite: la comprobación depende de la codificación de la extracción (un estudio podría
usar un ingrediente sin que se codificara) y no cubre trabajos posteriores a la búsqueda del 2026-10-11.
