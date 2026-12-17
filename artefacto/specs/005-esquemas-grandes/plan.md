# Implementation Plan: Esquemas grandes (estado dentro del agente mínimo, *tokens* por turno con EX no inferior)

**Branch**: `005-esquemas-grandes` (sin rama git; constitución, «Sin ramas por *feature*») | **Date**: 2026-12-02 |
**Spec**: [spec.md](spec.md)

**Input**: Especificación aprobada de `specs/005-esquemas-grandes/spec.md` (aclaraciones del 2026-12-02) y constitución
3.0.0.

## Summary

Se construyen, sin modelo, tres raíces de datos con el formato de SParC en las que el esquema de cada base se amplía con
tablas de distracción prefijadas por su base de origen (≈ 20, 50 y 100 tablas por base, anidadas y con semilla), y se
comprueba que el SQL de referencia devuelve lo mismo que en la base original. El arnés, la evaluación oficial y las
cuatro configuraciones congeladas (A0, C-min, A-min, A-min + estado) se ejecutan sobre cada raíz sin cambiar su código:
la CLI resuelve la raíz por nivel y la inyecta por los parámetros existentes. Un paquete nuevo `scale/` construye y
comprueba las bases y calcula, sin modelo, el informe por nivel (razón de *tokens* de entrada por turno y diferencia de
EX en t ≥ 2, con *bootstrap* pareado por diálogo) y la compuerta de eficiencia con registro previo. Un adaptador lleva
EHR-SeqSQL al mismo formato para una ejecución exploratoria con cifras agregadas. Detalle en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (`uv`), como S1–S3.

**Primary Dependencies**: las de S3 (`google-genai`, `sqlglot` ≥ 30.36.0, `langgraph`), sin dependencias nuevas salvo
que la iteración de FR-010 elija *embeddings* (se usarían por la misma API de Gemini; R6). En desarrollo `pytest`,
`ruff` y `mypy`.

**Storage**: archivos. Nuevos: `datos_externos/sparc_ampliado/{n20,n50,n100}/` y `datos_externos/ehrseqsql/`
(ignorados por git); versionados: `resultados/ampliacion/<nivel>/{manifiesto,comprobacion}.json`,
`resultados/escala/<id>/informe.{json,md}`, `resultados/compuerta/s4_*/`, `resultados/ehrseqsql/<id>/` (solo agregados)
y `specs/005-esquemas-grandes/preregistro.md`.

**Testing**: `pytest`. Unitarias: orden anidado y determinista de las distracciones, prefijos y colisiones, reescritura
del DDL y de `tables.json` (índices de Spider), comparación de resultados de la comprobación, razón de *tokens* con
*bootstrap*, regla de la compuerta en los bordes, adaptador de EHR-SeqSQL con un fichero sintético. Integración: base
ampliada de juguete de extremo a extremo con el modelo simulado en las cuatro configuraciones; evaluación oficial sobre
la raíz ampliada (`check-gold` al 100 %); regresión de un turno de S3 idéntico en la raíz original (R2).

**Target Platform**: Linux (portátil de la autora), sin GPU (D-A1).

**Project Type**: CLI + interfaz web local (las de S1).

**Performance Goals**: construir los tres niveles de las bases usadas en minutos; sin requisitos de latencia.

**Constraints**: configuraciones, *prompts*, instrucción de corrección, `config/estado.toml` y muestras de 003/004
congelados (salvo la iteración de FR-010); historial predicho; un solo modelo (gemini-2.5-flash-lite); límite en USD por
ejecución fijado por la autora; ni el grupo de rescate ni SParC *dev*; datos de EHR-SeqSQL fuera del repositorio.

**Scale/Scope**: ajuste con 225 diálogos × 4 configuraciones × 3 niveles; confirmación con hasta ≈ 829 diálogos × 2
configuraciones en n100; EHR-SeqSQL con 150 interacciones × 2 configuraciones. Gasto previsto del orden de 6–7 USD
(R8).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio o regla             | Comprobación                                                                                                              | Estado           |
|-------------------------------|---------------------------------------------------------------------------------------------------------------------------|------------------|
| I. D-A1                       | Solo API y componentes deterministas; los *embeddings*, si se usan, por API y sin entrenamiento                           | ✅               |
| I. D-A2                       | Solo *benchmarks* públicos (SParC *train*, EHR-SeqSQL); sin usuarios                                                       | ✅               |
| I. D-A3                       | Se reutiliza A-min (flujo fijo de 004); las herramientas quedan para S5                                                   | ✅ justificado (como 004) |
| II. Tipos de requisito        | Cada FR lleva tipo; las decisiones del plan son «Ingeniería» en research.md                                               | ✅               |
| III. Evaluación reproducible  | Historial predicho; QM, IM y EX oficiales con el mismo SQL de referencia en SParC ampliado; *tokens* y coste por turno; nivel y huella de la raíz en `run.json`; criterios en un registro previo | ✅ |
| IV. Sin eficacia sin ablación | A-min + estado frente a A-min (A → C de 3.0.0) con el mismo modelo, muestra y nivel; A0 y C-min como referencias           | ✅               |
| V. Integridad de cifras       | Informes, compuerta y macros por *script*; referencias de CRUSH4SQL y EHR-SeqSQL ya verificadas                            | ✅               |
| Datos y licencias             | SParC CC BY-SA 4.0 (bases ampliadas no versionadas); EHR-SeqSQL sin licencia: exploratorio, fuera del repositorio, solo agregados (regla de 3.0.0) | ✅ |
| Dependencias                  | `arnes estimate` antes de cada ejecución real, con la cota de una corrección por turno                                    | ✅               |
| Commits                       | Un commit por tarea; registro previo en un commit anterior a la primera ejecución de la confirmación                       | ✅               |

**Re-check tras la fase 1:** sin cambios. El único archivo no nuevo con cambio de comportamiento es
`agentic/config.py` (el extractor recibe la raíz que ya tenía el ejecutor), cubierto por la prueba de regresión de R2.
Puerta superada.

## Project Structure

### Documentation (this feature)

```text
specs/005-esquemas-grandes/
├── spec.md
├── plan.md              # este archivo
├── research.md          # fase 0 (R1–R10)
├── data-model.md        # fase 1
├── quickstart.md        # fase 1
├── contracts/
│   ├── ampliacion.md    # raíz por nivel, manifiesto, comprobación
│   └── cli.md           # órdenes nuevas o ampliadas
├── preregistro.md       # antes de la confirmación
├── checklists/requirements.md
└── tasks.md             # speckit-tasks
```

### Source Code (repository root: `artefacto/`)

```text
artefacto/
├── src/schema_agent/
│   ├── scale/                      # NUEVO (FR-001–FR-004, FR-008, FR-009, FR-012–FR-014)
│   │   ├── levels.py               # Level (StrEnum: original, n20, n50, n100); resolución de la raíz de datos
│   │   ├── enlarge.py              # DistractorPlan (orden anidado con semilla); SchemaEnlarger (DDL, datos, tables.json)
│   │   ├── goldcheck.py            # GoldCheck: SQL de referencia en base original y ampliada → GoldCheckReport
│   │   ├── ratio.py                # TokenRatioBootstrap (razón de sumas y ΔEX en el mismo remuestreo)
│   │   ├── report.py               # ScaleEstimator → ScaleEstimate por nivel (JSON + Markdown)
│   │   └── gate.py                 # EfficiencyGate (criterios del registro previo) → EfficiencyGateReport
│   ├── external/ehrseqsql.py       # NUEVO (FR-015, FR-016): adaptador al formato de SParC; procedencia
│   ├── agentic/config.py           # el extractor usa self.root (R2)
│   ├── harness/estimate.py         # + nivel; tamaño del esquema recibido
│   └── cli.py                      # + enlarge, scale-report, efficiency-gate, ehrseqsql-import; --level/--data-root
├── tests/{unit,integration}/
└── resultados/{ampliacion,escala,compuerta,ehrseqsql}/
analysis/src/tesis/cifras_s4.py     # NUEVO (cierre): macros \sCuatro… y figura por nivel
latex/tesis/cifras_s4.tex           # generado
```

**Structure Decision**: mismo paquete `schema_agent`. `scale/` depende de `data`, `harness/sql_exec`, `metrics` y
`gate/stats` (intervalos), y nada de lo congelado importa de `scale/`. El adaptador de EHR-SeqSQL vive aparte
(`external/`) porque su procedencia y licencia tienen reglas propias.

## Diseño del código

Como en 003 y 004 (núcleo inmutable, R14 de 003):

- **Objetos de valor inmutables:** `DistractorPlan`, `EnlargedDb` (manifiesto por base), `GoldCheckReport`,
  `ScaleEstimate`, `EfficiencyGateReport`, `Provenance`.
- **Funciones puras** para lo decidible sin base: `distractor_order(target, pool, seed)`, `take_until(order, total)`,
  `prefixed(db, table)`, `rewrite_ddl(ddl, renames)`, `extend_tables_entry(entry, additions)`, `same_result(a, b,
  ordered)`, `token_ratio(records_a, records_b)`.
- **Efectos en el borde:** la escritura de bases y de `tables.json` en `SchemaEnlarger.build(level)`, atómica (directorio
  temporal y renombrado) y que se niega a sobrescribir una raíz con otra huella.
- **Tipos y calidad:** `StrEnum`, `ruff` y `mypy --strict` en `scale/` y `external/`; código en inglés, documentación
  en español; primero la prueba.

## Complexity Tracking

Sin violaciones de la constitución que justificar.
