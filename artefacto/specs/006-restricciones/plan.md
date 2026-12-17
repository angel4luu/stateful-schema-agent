# Implementation Plan: Restricciones heredadas (módulo de decisión por restricción y edición del SQL previo)

**Branch**: `006-restricciones` (sin rama git; constitución, «Sin ramas por *feature*») | **Date**: 2026-12-08 |
**Spec**: [spec.md](spec.md)

**Input**: Especificación aprobada de `specs/006-restricciones/spec.md` (aclaración Q1 del 2026-12-08) y constitución
3.1.0.

## Summary

Se añade un paquete `inherit/` con un módulo de dos partes. La primera, sin modelo, enumera las restricciones del SQL
predicho en el turno anterior (tablas, condiciones, agrupación, orden y límite, columnas) a partir del árbol de
`sqlglot`, con la misma comprobación de análisis que el estado. La segunda obtiene del modelo una decisión por
restricción (conservar, quitar o cambiar) y la inserta en la instrucción de generación, junto con la indicación de
editar el SQL previo. El módulo envuelve, sin cambiarlas, la configuración de una llamada que usan A-min (A0) y
A-min-estado-col (C-min con candidatas por *embeddings*). En Ag+E2 la decisión se calcula una vez por turno y la
reutilizan el primer intento y el respaldo.

Se registran seis configuraciones nuevas, una por brazo y variante (V1–V3 de FR-006). El ajuste reutiliza las
ejecuciones ya hechas de A-min y A-min-estado-col en `s2_tuning_s2026_n225` con n100, de modo que solo se pagan las
variantes. La compuerta usa diálogos de CoSQL *train* ampliado que siguen a los 900 de R21 en el mismo orden con semilla.
Su análisis reutiliza el *bootstrap* pareado de `gate/stats.py` y lleva al código, con pruebas, las reglas de herencia
de R22 y de `diseno.py`. Detalle en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`uv`), como S1–S4.

**Primary Dependencies**: las de S4 (`google-genai`, `sqlglot` ≥ 30.36.0, `langgraph`), sin dependencias nuevas. En
desarrollo `pytest`, `ruff` y `mypy`.

**Storage**: archivos.
- Nuevos versionados:
  - `src/schema_agent/inherit/prompts/{decision,seccion_v1,seccion_v2,seccion_v3}.txt`;
  - `resultados/muestras/s4b_cosql_s2026_n<N>.json`;
  - `resultados/restricciones/ajuste/informe.{json,md}`;
  - `resultados/restricciones/compuerta/informe.{json,md}`;
  - `specs/006-restricciones/preregistro.md`.
- Las ejecuciones quedan en `runs/` (ignorado por git), como siempre.

**Testing**: `pytest`.
- Unitarias:
  - enumeración de restricciones, con ramas de UNION/INTERSECT/EXCEPT, subconsultas y SQL no analizable;
  - análisis de la respuesta de decisión (completa, incompleta, duplicada, etiqueta desconocida);
  - inserción de la sección en el *prompt* congelado, en el anclaje único;
  - caché de la decisión por turno;
  - reglas de herencia sobrante y omitida, contrastadas con los recuentos de `sobreherencia.json` y `diseno.json`;
  - criterios de la compuerta en los bordes.
- Integración:
  - las seis configuraciones con el modelo simulado, en una base de juguete y en la raíz n100;
  - regresión: A-min y A-min-estado-col dan el mismo *prompt* y las mismas huellas que antes (SC-002).

**Target Platform**: Linux (portátil de la autora), sin GPU (D-A1).

**Project Type**: CLI (`uv run arnes`).

**Performance Goals**: sin requisitos de latencia; la enumeración es local y de milisegundos.

**Constraints**:
- Congelados en 004 y 005 (no se tocan):
  - A0, C-min, `_CMinWith`, `AMinStateEscalation` y la instrucción de corrección;
  - `config/estado.toml`, `config/estado_col.toml` y `config/precios.toml`;
  - la raíz n100 y las muestras existentes.
- Ejecución:
  - un solo modelo (gemini-2.5-flash-lite, temperatura 0);
  - historial predicho;
  - límite en USD por ejecución fijado por la autora.
- Datos:
  - SParC *dev* no se usa;
  - de CoSQL solo se versionan agregados.

**Scale/Scope**:
- Ajuste: 225 diálogos (780 turnos, 555 con t ≥ 2), con 3 variantes en Ag+E2 y la elegida en Ag.
- Compuerta: hasta 1018 diálogos de CoSQL × 4 configuraciones.
- Gasto previsto (estimación de planificación; R9): ≈ 2 USD en el ajuste y ≈ 10 USD en la compuerta, con el tamaño
  máximo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio o regla      | Comprobación                                                                                                                      | Estado                    |
|------------------------|-----------------------------------------------------------------------------------------------------------------------------------|---------------------------|
| I. D-A1                | Solo *prompting* por API y un enumerador determinista; sin entrenamiento                                                          | ✅                        |
| I. D-A2                | Solo *benchmarks* públicos (SParC *train*, CoSQL *train*); sin usuarios                                                           | ✅                        |
| I. D-A3                | El módulo es un paso fijo antes de la generación en el flujo mínimo de 004; el enumerador queda como herramienta reutilizable en S5 | ✅ justificado (como 004–005) |
| II. Tipos              | FR-001 a FR-015 tipados en la especificación; cada decisión de research.md declara su tipo                                        | ✅                        |
| II. Soporte RSL        | FR-001 (apoyo parcial, S4 sin datos, compensado por la compuerta) y FR-002 (S4 sin datos) citan su clase, cifra y veredicto        | ✅                        |
| III. Historial predicho | El módulo lee `previous_predicted_sql`; nunca el SQL de referencia                                                                | ✅                        |
| III. Por turno y coste  | El registro de cada turno añade restricciones, decisión, llamadas, *tokens* y coste del módulo (FR-004); los informes dan la EX por posición del turno y la latencia (FR-008) | ✅                        |
| III. Registro previo    | Variante, n, semilla, datos y criterios en un commit anterior a la compuerta (FR-011); el ajuste se marca exploratorio            | ✅                        |
| IV. Ablación            | Contraste con y sin módulo, mismo modelo, datos y versión, en los dos brazos (FR-005, FR-013)                                     | ✅                        |
| IV. Nulos               | Un resultado negativo o no concluyente se informa, sin segunda ronda (FR-013)                                                     | ✅                        |
| V. Cifras               | Las cifras de la tesis salen de `analysis/src/tesis/cifras_s4b.py`; las de este plan son estimaciones de planificación            | ✅                        |
| Datos y licencias       | CoSQL (CC BY-SA 4.0) fuera del repositorio; solo agregados versionados (FR-015)                                                   | ✅                        |
| Sin ramas               | Rama principal; commit por documento aprobado                                                                                     | ✅                        |

**Re-check after Phase 1 design:** sin cambios. El diseño no toca código congelado. La única extensión de una pieza
existente es que el envoltorio obtiene el *prompt* y los detalles de C-min por su método `_prepare`, que ya existe.
SC-002 lo cubre con una prueba de regresión (R3).

## Project Structure

### Documentation (this feature)

```text
specs/006-restricciones/
├── plan.md              # este archivo
├── research.md          # Fase 0: decisiones R1–R10
├── data-model.md        # Fase 1: entidades del módulo, registros e informes
├── quickstart.md        # Fase 1: validación de extremo a extremo
├── contracts/
│   ├── modulo.md        # interfaz del módulo y de las configuraciones
│   └── cli.md           # órdenes nuevas del arnés
├── preregistro.md       # tras el ajuste (US2), antes de la compuerta (US3)
└── tasks.md             # speckit-tasks (no lo crea este comando)
```

### Source Code (artefacto/)

```text
src/schema_agent/
├── inherit/                    # nuevo
│   ├── __init__.py
│   ├── constraints.py          # InheritedConstraint, ConstraintEnumerator (sqlglot; sin modelo)
│   ├── decision.py             # Decision, DecisionParser, DecisionStep (llamada aparte, V1/V3)
│   ├── section.py              # bloque de la instrucción por variante e inserción en el prompt
│   ├── wrapper.py              # InheritWrapper: envuelve A0 o C-min, caché de la decisión por turno
│   ├── configs.py              # @register de las seis configuraciones
│   ├── heritage.py             # reglas de herencia sobrante (R22) y omitida (diseno.py)
│   ├── report.py               # informe de ajuste y de la compuerta (bootstrap de gate/stats.py)
│   └── prompts/{decision,seccion_v1,seccion_v2,seccion_v3}.txt
├── configs/base.py             # _load_builtin importa inherit.configs (una línea)
└── cli.py                      # órdenes inherit-report, inherit-power, inherit-gate

resultados/exploracion/s4b/muestra.py   # muestra de la compuerta (continúa el orden de R21)
analysis/src/tesis/cifras_s4b.py        # macros de la iteración 4 (en el repositorio raíz)

tests/
├── unit/inherit/test_{constraints,decision,section,wrapper,heritage,report}.py
└── integration/test_inherit_configs.py
```

**Structure Decision**: un paquete nuevo junto a `agentic/` y `scale/`, como en 005, para que el código congelado no
cambie. El registro de configuraciones es el de siempre (`configs/base.register`). La CLI añade tres órdenes sin
modificar `run`, `estimate` ni `metrics`.

## Diseño del código

- **Enumeración (`constraints.py`).**
  - Comprueba primero `SqlElementExtractor.extract(sql).parse_status is OK`, de modo que «analizable» significa lo
    mismo que en el estado.
  - Recorre después el árbol de `sqlglot` (dialecto `sqlite`) del nivel superior y de cada rama de una operación de
    conjuntos. Las clases y el orden de las restricciones están en R2.
  - No lanza excepciones: devuelve un `Enumeration` con estado `ok`, `empty`, `unparseable` o `first_turn`.
- **Decisión (`decision.py`).**
  - *Prompt* corto, sin esquema: preguntas anteriores, SQL previo, pregunta actual y lista numerada `C1…Cn`.
  - El parser exige una línea por identificador, con `keep`, `drop` o `change: <texto>`. Si no se cumple, la decisión
    es inválida y el turno sigue sin módulo (FR-003).
- **Sección (`section.py`).**
  - Inserta el bloque de la variante antes de la línea `Current question:`, el anclaje único de `a0.txt` y
    `estado.txt`; si el anclaje no aparece exactamente una vez, se lanza un error.
  - En V2 sustituye además la línea final `Answer only with the SQL query, with no explanation.` por la instrucción de
    responder con las líneas de decisión y el SQL en un bloque ```sql (R4). `extract_sql` ya toma el primer bloque
    ```sql.
- **Envoltorio (`wrapper.py`).**
  - `InheritWrapper(inner, client, variant)` cumple `SingleCallConfig`. Su `build_prompt` llama a `inner` (`_prepare`
    en C-min, `build_prompt` en A0) y añade la sección.
  - Su `answer` hace una llamada de generación con el cliente de `inner` y conserva los detalles del estado.
  - La decisión se guarda en una caché por la huella de la entrada sin el esquema (`db_id`, turno, preguntas, SQL previos y pregunta actual), igual en el subesquema y en el esquema completo, de modo que la corrección, la
    estimación y el respaldo no repiten la llamada.
- **Configuraciones (`configs.py`).**
  - `A-min-r{1,2,3}` = `AgenticConfig(InheritWrapper(ConfigA0))`.
  - `A-min-estado-col-r{1,2,3}` = `AMinStateKeepColumns`, con `inner` envuelto y `full` = `A-min-r{k}`, que comparte
    con el primer intento el mismo envoltorio y la misma caché.
  - `_reserve` suma la cota de la llamada de decisión.
- **Informes (`heritage.py`, `report.py`).**
  - Las reglas se llevan al código tal cual; una prueba reproduce las cifras versionadas de R22 y de `diseno.json`
    sobre los registros de R21, si están en `runs/`, y se omite si no están.
  - El informe empareja ejecuciones por `(diálogo, turno)` y comprueba muestra, modelo y raíz.
  - Mide la ΔEX en t ≥ 2 con `PairedBootstrap` (10 000 remuestras, semilla 2026) y da la tasa de aplicación y de
    fallo del módulo y la proporción de herencia sobrante y omitida por configuración.
  - La compuerta rechaza ejecuciones sin la referencia del registro previo.

## Complexity Tracking

| Violación | Por qué se necesita | Alternativa más simple descartada |
|-----------|---------------------|-----------------------------------|
| Seis configuraciones registradas (dos brazos × tres variantes) en lugar de una opción `--variant` | El nombre de la configuración queda en `run.json` y en el registro previo sin tocar `run` ni la reanudación | Opción de CLI: cambia el formato de `run.json` y la comprobación al reanudar |
