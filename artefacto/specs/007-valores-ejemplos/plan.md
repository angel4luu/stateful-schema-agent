# Implementation Plan: Ejemplos en la entrada y búsqueda de valores

**Branch**: `007-valores-ejemplos` (sin rama git; constitución, «Sin ramas por *feature*») | **Date**: 2026-12-09 |
**Spec**: [spec.md](spec.md)

**Input**: Especificación aprobada de `specs/007-valores-ejemplos/spec.md` (a7d448a; Q1 A, Q2 A) y constitución 3.1.0.

## Summary

Se añade un paquete `fewshot/` con dos piezas sin modelo de generación propio.

1. **Ejemplos.** Un banco de turnos de SParC *train* sin los diálogos de la muestra de ajuste, partido en primeros
   turnos y turnos de seguimiento (estos con su turno anterior). Por cada turno se recuperan los k ejemplos más parecidos
   de otras bases, por similitud de vectores de la pregunta con la fuente de *embeddings* de 005, y se insertan en la
   instrucción de generación antes de la línea `Current question:`, sin texto de instrucción salvo un encabezado fijo.
2. **Búsqueda de valores.** Antes de que el flujo agéntico ejecute el SQL, cada literal de texto comparado con una
   columna se contrasta con los valores reales de esa columna en la base de la evaluación y se sustituye por el único
   valor igual sin distinguir mayúsculas ni espacios en los extremos.

Un envoltorio de la configuración de una llamada (como `InheritWrapper` de 006) añade los ejemplos y, si la variante lo
pide, la búsqueda de valores. Se registran doce configuraciones: dos brazos × tres variantes (V1–V3) × con y sin búsqueda
de valores. El ajuste reutiliza las ejecuciones sin componente de 005 (las mismas de 006, R7). El informe y la potencia
reutilizan el emparejamiento, el *bootstrap* pareado y el cálculo de potencia de 006. Detalle en
[research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`uv`), como S1–S4b.

**Primary Dependencies**: las de S4b (`google-genai`, `sqlglot` ≥ 30.36.0, `langgraph`), sin dependencias nuevas. En
desarrollo `pytest`, `ruff` y `mypy`.

**Storage**: archivos.
- Nuevos versionados:
  - `src/schema_agent/fewshot/prompts/ejemplos.txt` (encabezado y formato del bloque);
  - `resultados/ejemplos/ajuste/informe.{json,md}`, `potencia.json` y, si procede, `decision.md`;
  - `resultados/ejemplos/compuerta/informe.{json,md}` y `resultados/muestras/s4c_cosql_s2026_n<N>.json` (si hay
    compuerta);
  - `specs/007-valores-ejemplos/preregistro.md` (si hay compuerta).
- Caché de vectores del banco y de las preguntas en `runs/cache/` (ignorada por git); ejecuciones en `runs/`.

**Testing**: `pytest`.
- Unitarias:
  - banco: exclusión de la muestra de ajuste, partición por turno, turno anterior en los de seguimiento;
  - recuperación: exclusión de la base, orden y desempate, k mayor que los candidatos, texto de V3;
  - bloque: inserción en el anclaje único, orden de los ejemplos, huella del *prompt*;
  - búsqueda de valores: igualdad, `IN`, alias y columnas sin calificar, coincidencia exacta, ambigua, sin coincidencia,
    LIKE y números sin tocar, SQL no analizable;
  - reglas de error de selección y de valores, contrastadas con `fallos.json` y `diseno.json` si los registros de R21
    están en `runs/` (se omiten si no);
  - informe y criterios de la compuerta en los bordes.
- Integración:
  - las doce configuraciones con el modelo simulado y un *embedder* fijo, en una base de juguete y en la raíz n100;
  - regresión: A-min y A-min-estado-col dan el mismo *prompt* y las mismas huellas que antes (SC-002).

**Target Platform**: Linux (portátil de la autora), sin GPU (D-A1).

**Project Type**: CLI (`uv run arnes`).

**Performance Goals**: sin requisitos de latencia. La recuperación es un producto escalar sobre unos 8 000 vectores
en memoria y la búsqueda de valores, una consulta SQLite por literal; las dos se miden en la latencia por turno
(FR-011).

**Constraints**:
- Congelados en 004–006 (no se tocan):
  - A0, C-min, `_CMinWith`, `AMinStateEscalation`, `AMinStateKeepColumns` y la instrucción de corrección;
  - `config/*.toml`, la raíz n100, las muestras existentes y el paquete `inherit/`, salvo importar sus utilidades.
- Ejecución: un solo modelo (gemini-2.5-flash-lite, temperatura 0); historial predicho; límite en USD por ejecución
  fijado por la autora.
- Datos: banco solo de SParC *train*; SParC *dev* no se usa; de CoSQL solo se versionan agregados.

**Scale/Scope**:
- Banco: 3034 − 225 = 2809 diálogos (9025 − 780 = 8245 turnos; 130 bases; 4 diálogos sin turnos, de modo que 2805 aportan ejemplos).
- Ajuste: 225 diálogos (780 turnos), 3 variantes en Ag+E2, la elegida con búsqueda de valores y, si se sigue, con Ag.
- Compuerta: hasta 1018 diálogos de CoSQL × 4 configuraciones.
- Gasto previsto (estimación de planificación; R10): < 0,1 USD en vectores, ≈ 2,5 USD en el ajuste y ≈ 13 USD en la
  compuerta con el tamaño máximo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio o regla       | Comprobación                                                                                                                   | Estado                        |
|-------------------------|--------------------------------------------------------------------------------------------------------------------------------|-------------------------------|
| I. D-A1                 | Solo *prompting* por API, vectores de un modelo público y consultas SQLite; sin entrenamiento                                  | ✅                            |
| I. D-A2                 | Solo *benchmarks* públicos (SParC *train*, CoSQL *train*); sin usuarios                                                        | ✅                            |
| I. D-A3                 | Los ejemplos y la búsqueda de valores son pasos fijos del flujo mínimo de 004; la búsqueda queda como herramienta para S5       | ✅ justificado (como 004–006) |
| II. Tipos               | FR-001 a FR-019 tipados en la especificación; cada decisión de research.md declara su tipo                                     | ✅                            |
| II. Soporte RSL         | FR-005 cita su clase y cifra; FR-001 se declara Innovador (la revisión no tiene clase para ejemplos)                            | ✅                            |
| III. Historial predicho | Los ejemplos se eligen por la pregunta (y la anterior en V3); nunca por el SQL de referencia del turno                          | ✅                            |
| III. Por turno y coste  | El registro de cada turno añade ejemplos, literales cambiados, *tokens*, coste y latencia; los informes dan la EX por posición | ✅                            |
| III. Registro previo    | Variante, búsqueda de valores, n, semilla, datos y criterios en un commit anterior a la compuerta (FR-015)                     | ✅                            |
| IV. Ablación            | Contraste con y sin componente, mismo modelo, datos y versión, en los dos brazos (FR-007, FR-017)                              | ✅                            |
| IV. Nulos               | Resultado negativo o no concluyente informado, sin segunda ronda (FR-017); regla R8 de 006 si el ajuste no mejora (FR-014)     | ✅                            |
| V. Cifras               | Las cifras de la tesis salen de `analysis/src/tesis/cifras_s4c.py`; las de este plan son estimaciones de planificación         | ✅                            |
| Datos y licencias       | SParC (CC BY-SA 4.0) y CoSQL fuera del repositorio; solo identificadores del banco y agregados versionados (FR-019)             | ✅                            |
| Sin ramas               | Rama principal; commit por documento aprobado                                                                                  | ✅                            |

**Re-check after Phase 1 design:** sin cambios. El diseño no toca código congelado: el envoltorio reutiliza
`_prepare` de C-min y `build_prompt` de A0, como en 006 (R3 de 006), y SC-002 lo cubre con una prueba de regresión.

## Project Structure

### Documentation (this feature)

```text
specs/007-valores-ejemplos/
├── plan.md              # este archivo
├── research.md          # Fase 0: decisiones R1–R11
├── data-model.md        # Fase 1: banco, recuperación, corrección de valores, registros e informes
├── quickstart.md        # Fase 1: validación de extremo a extremo
├── contracts/
│   ├── modulo.md        # interfaz del paquete y de las configuraciones
│   └── cli.md           # órdenes nuevas del arnés
├── preregistro.md       # tras el ajuste (US2), antes de la compuerta (US3), si la hay
└── tasks.md             # speckit-tasks (no lo crea este comando)
```

### Source Code (artefacto/)

```text
src/schema_agent/
├── fewshot/                    # nuevo
│   ├── __init__.py
│   ├── types.py                # BankItem, Retrieval, ValueFix, FewshotVariant
│   ├── bank.py                 # ExampleBank: SParC train sin la muestra de ajuste; dos grupos
│   ├── retrieval.py            # ExampleRetriever: vectores, exclusión de la base, k, texto por variante
│   ├── block.py                # bloque de ejemplos e inserción en el anclaje `Current question: `
│   ├── values.py               # ValueFixer (sqlglot + SQLite de solo lectura)
│   ├── wrapper.py              # FewshotWrapper: envuelve A0 o C-min; ejemplos y búsqueda de valores
│   ├── configs.py              # @register de las doce configuraciones
│   ├── errors.py               # reglas de error de selección (fallos.py) y de valores (diseno.py)
│   ├── report.py               # informe de ajuste y de la compuerta (reutiliza inherit/report.py y gate/stats.py)
│   └── prompts/ejemplos.txt
├── configs/base.py             # _load_builtin importa fewshot.configs (una línea)
└── cli.py                      # órdenes fewshot-bank, fewshot-report, fewshot-power, fewshot-gate

resultados/exploracion/s4c/muestra.py   # muestra de la compuerta (continúa el orden de R21), si la hay
analysis/src/tesis/cifras_s4c.py        # macros de la iteración 5 (en el repositorio raíz)

tests/
├── unit/test_fewshot_{bank,retrieval,block,values,wrapper,configs,errors,report}.py
├── unit/test_cli_fewshot.py
└── integration/test_fewshot_configs.py
```

**Structure Decision**: un paquete nuevo junto a `inherit/`, como en 005 y 006, para que el código congelado no
cambie. El registro de configuraciones es el de siempre (`configs/base.register`). La CLI añade órdenes sin modificar
`run`, `estimate` ni `metrics`.

## Diseño del código

- **Banco (`bank.py`).**
  - Lee SParC *train* con `load_dialogues("train")` y quita los índices de `s2_tuning_s2026_n225.json`.
  - Cada turno es un `BankItem` con diálogo, turno, base, pregunta, SQL de referencia y, desde el turno 2, la pregunta
    y el SQL anteriores. Dos grupos: primeros turnos y seguimientos.
  - Huella del banco (`bank_sha256`) a partir de los identificadores, para el registro y el informe.
- **Recuperación (`retrieval.py`).**
  - Texto de consulta y de documento: la pregunta (V1, V2) o «pregunta anterior | pregunta» (V3, solo en t ≥ 2).
  - Vectores con `CachedEmbedder` (`gemini-embedding-001`, 768 dimensiones, tarea `SEMANTIC_SIMILARITY`) en una caché
    propia; el banco se calcula una vez con `fewshot-bank` y límite de gasto.
  - Turno 1 → grupo de primeros turnos; t ≥ 2 → grupo de seguimientos. Excluye la base del turno; ordena por coseno
    descendente y desempata por (diálogo, turno). Devuelve los k primeros o los que haya.
- **Bloque (`block.py`).**
  - Encabezado fijo y ejemplos en orden creciente de parecido (el más parecido, junto a la pregunta).
  - Inserta antes de `Current question: ` (anclaje de `inherit/section.py`); error si no aparece exactamente una vez.
- **Búsqueda de valores (`values.py`).**
  - Recorre con `sqlglot` (dialecto `sqlite`) las comparaciones `=`, `!=`/`<>` e `IN` entre una columna y literales de
    texto; resuelve la tabla por el alias o, sin calificador, por la única tabla del ámbito que tiene la columna.
  - Consulta de solo lectura: valores distintos con `lower(trim(valor)) = lower(trim(literal))`. Exacto → sin cambio;
    uno → sustituye; ninguno o varios → sin cambio, con motivo. No toca LIKE, números ni SQL no analizable.
- **Envoltorio (`wrapper.py`).**
  - `FewshotWrapper(inner, retriever, k, fixer | None)` cumple `SingleCallConfig`. `build_prompt` toma el *prompt* de
    `inner` y añade el bloque; `answer` hace la llamada de generación y, si hay `fixer`, corrige el SQL antes de
    devolverlo, de modo que el flujo agéntico ejecuta el SQL corregido.
  - La recuperación se guarda por turno (misma pregunta en el primer intento y en el respaldo).
  - Si el flujo produce una corrección, la configuración externa aplica también la búsqueda al SQL corregido.
- **Configuraciones (`configs.py`).**
  - `A-min-ej{1,2,3}[v]` = `AgenticConfig(FewshotWrapper(ConfigA0))`.
  - `A-min-estado-col-ej{1,2,3}[v]` = `AMinStateKeepColumns` con `inner` envuelto y `full` = `A-min-ej{k}[v]`,
    compartiendo la recuperación.
- **Informes (`errors.py`, `report.py`).**
  - Las reglas de selección (`fallos.py`, `clasificar`) y de valores (`diseno.py`, `enmascarar`) se llevan al código tal
    cual, con una prueba que reproduce las cifras versionadas.
  - El informe reutiliza `validate_pair`, `public_data` y las métricas de `inherit/report.py`, el `PairedBootstrap` de
    `gate/stats.py` y `PowerCalculator` (margen 2 pp), y añade los errores de selección y de valores y los literales
    cambiados.

## Complexity Tracking

| Violación | Por qué se necesita | Alternativa más simple descartada |
|-----------|---------------------|-----------------------------------|
| Doce configuraciones registradas (dos brazos × tres variantes × búsqueda de valores) en lugar de opciones de CLI | El nombre de la configuración queda en `run.json` y en el registro previo sin tocar `run` ni la reanudación (como en 006) | Opciones `--k`/`--values`: cambian el formato de `run.json` y la comprobación al reanudar |
