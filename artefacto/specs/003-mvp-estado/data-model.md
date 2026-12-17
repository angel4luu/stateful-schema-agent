# Data Model: Prueba de concepto del estado explícito del esquema

Entidades de la especificación (Key Entities) con sus campos; nombres de campo en inglés, como el código. Las entidades
de S1 (Dialogue, TurnInput, TurnRecord, Run, MetricsSummary) no cambian salvo lo indicado.

**Implementación (R14):** cada entidad es un objeto de valor inmutable (`@dataclass(frozen=True, slots=True)`) con
`to_dict()`; los conjuntos son `frozenset` y se serializan ordenados; los valores cerrados son `StrEnum`: `Role`
(`select`, `filter`, `group`, `order`), `ItemKind` (`table`, `column`, `value`, `join`), `ParseStatus` (`ok`,
`unparseable`, `empty`), `TableOrigin` (`state`, `neighbour`, `candidate`, `fallback`), `Fallback` (`full_schema`,
`candidate_neighbours`). Las clases con comportamiento (extractor, rastreador, vistas, evaluadores) están en
[contracts/estado.md](contracts/estado.md) y en plan.md, «Diseño del código».

## DbSchema (Esquema de una base) — `data/schema.py`

| Campo | Tipo | Regla |
|---|---|---|
| `db_id`, `ddl` | str | `ddl` idéntico al de S1 (R8 de 002) |
| `tables` | tuple[str, ...] | Minúsculas, en el orden de `sqlite_master` |
| `columns` | dict[str, tuple[str, ...]] | Tabla → columnas en minúsculas |
| `foreign_keys` | frozenset[(str, str, str, str)] | (tabla, columna, tabla referida, columna referida), declaradas o de `tables.json` |
| `fk_complement` | int | Como en S1 |

## Elements (Elementos de un SQL) — R2

| Campo | Tipo | Regla |
|---|---|---|
| `tables` | set[str] | Nombres reales en minúsculas (alias resueltos) de `FROM`/`JOIN` y subconsultas |
| `columns` | dict[str, set[Role]] | `tabla.columna` → roles ⊆ {`select`, `filter`, `group`, `order`}; sin `*`; columnas de `ON` excluidas |
| `values` | set[(str, str, str)] | (`tabla.columna`, operador, literal normalizado) |
| `joins` | set[(str, str)] | Par canónico ordenado lexicográficamente |
| `parse_status` | `"ok"` \| `"unparseable"` \| `"empty"` | `empty`: SQL vacío; `unparseable`: error de análisis o calificación |
| `error` | str \| None | Mensaje del analizador si `unparseable` |

Invariante: toda columna, valor o unión pertenece a una tabla de `tables`.

## StateItem (Elemento del estado)

| Campo | Tipo | Regla |
|---|---|---|
| `kind` | `"table"` \| `"column"` \| `"value"` \| `"join"` | |
| `key` | str \| tuple | Identidad según R2 |
| `roles` | set[Role] | Solo columnas; los del último SQL que la contiene |
| `origin` | int | Turno en que se añadió |
| `age` | int | Turnos desde su último uso; 0 si aparece en el último SQL |

## SchemaState (Estado del esquema) — R3

| Campo | Tipo | Regla |
|---|---|---|
| `version` | int | Turno del último SQL aplicado (0 = vacío) |
| `items` | dict[key, StateItem] | Solo elementos con `age` ≤ θ |
| `theta` | int | De `config/estado.toml` (θ ∈ {1, 2, 3}) |

Transiciones: ver R3 (orden: no analizable → reinicio → añadir/conservar → envejecer → retirar). `SchemaState.apply()`
devuelve un estado nuevo y su `Trace`; `StateTracker.replay(history)` devuelve la secuencia de estados y trazas.

## Trace (Traza de transición)

| Campo | Tipo | Regla |
|---|---|---|
| `turn` | int | Turno del SQL aplicado |
| `sql` | str | SQL que causa la transición |
| `parse_status` | str | Como en Elements |
| `reset` | bool | Si se aplicó el reinicio |
| `added`, `kept`, `aged`, `retired` | list[key] | Ordenadas |

## RestrictedSchema (Subesquema restringido) — R5

| Campo | Tipo | Regla |
|---|---|---|
| `tables` | dict[str, Origin] | Tabla → `state` \| `neighbour` \| `candidate` \| `fallback` (precedencia en ese orden) |
| `full_schema` | bool | True en turno 1, con estado vacío o por respaldo |
| `ddl` | str | `CREATE TABLE` de las tablas elegidas, en el orden del esquema |
| `params` | {`depth`, `k`, `fallback`} | De `config/estado.toml` |

## StateParams (Parámetros del ajuste) — `config/estado.toml`

| Campo | Tipo | Valor inicial (iteración 0) |
|---|---|---|
| `theta` | int | 2 |
| `render_variant` | str | `"lists_v0"` |
| `instruction` | str | Línea de R4 |
| `fields` | list[str] | `["tables", "columns", "values", "joins"]` |
| `neighbour_depth` | int | 1 |
| `candidates_k` | int | 3 |
| `fallback` | str | `"full_schema"` |
| `sha256` | str | Huella del archivo; entra en `run.json` |

## ConfigOutput (ampliado) — R9

Campo nuevo `details: dict` (vacío por defecto; registros de S1 válidos):

| Clave | Configuraciones | Contenido |
|---|---|---|
| `prev_parse_status` | B1-min, B2-min, C-min | Estado del análisis de SQL_t−1 |
| `state_block` | B1-min, B2-min, C-min | Texto mostrado al modelo (vacío en el turno 1) |
| `state` | B2-min, C-min | Elementos con origen y edad antes del turno |
| `trace` | B2-min, C-min | Traza de la última transición |
| `restricted` | C-min | `RestrictedSchema` sin `ddl` |

## Run (ampliado)

Campos nuevos: `params_sha256` (huella de `config/estado.toml`; vacía en P y A0), `prereg` ({`path`, `sha256`,
`commit`} o vacío). La reanudación exige que coincidan.

## Groups (Grupos de bases) — R6

| Campo | Tipo | Regla |
|---|---|---|
| `seed` | int | 2026 |
| `source_sha256` | str | Huella de `train.json` |
| `shares` | {tuning, confirmation, rescue} | 0,15 / 0,55 / 0,30 de los diálogos de ≥ 4 turnos |
| `groups` | dict[group, list[db_id]] | Disjuntos; su unión = las 140 bases |
| `capacity` | dict[group, {n4plus, n3}] | Diálogos disponibles por grupo |

## Sample (ampliado)

Campos nuevos: `group` (`tuning` \| `confirmation` \| `rescue`) y `criteria` (texto fijo de R6). Comprobación: todas
las bases de la muestra pertenecen a su grupo.

## TuningIteration (Iteración de ajuste) — sección de research.md

| Campo | Regla |
|---|---|
| `id`, `date`, `stage` (`B` \| `C`) | B ≤ 3 iteraciones, C ≤ 2 |
| `change`, `expected` | Anotados y versionados antes de ejecutar |
| `run_ids` | Ejecuciones de la iteración |
| `criterion_value`, `kept` | EX t ≥ 2 de B2-min (B) o de C-min con G1(b) ≥ 95 % (C); empate → no se conserva |

## Preregistration (Registro previo) — `preregistro.md`

Criterios G1–G4 y umbrales, n con SE_aj y diferencia mínima detectable, semilla y remuestras del *bootstrap*, huellas
de las plantillas y de `config/estado.toml`, versiones de las configuraciones, muestra de confirmación (ruta y
huella), segundo modelo; commit propio.

## GateReport (Informe de la compuerta) — `resultados/compuerta/<id>/`

| Campo | Contenido |
|---|---|
| `runs` | Identificadores de las cuatro ejecuciones y referencia común al registro previo |
| `g1` | (a) % y elementos que fallan; cobertura y margen de recuperación; (b) % de turnos con todas las tablas |
| `g2` | Diferencia de EX en t ≥ 2, intervalo al 95 %, umbral, veredicto |
| `g3` | Diferencia de IM; diferencias por grupo de turno; veredicto |
| `g4` | Coste medio por turno de A0, B2-min y C-min; veredicto |
| `gate` | `passed` \| `failed`, con el criterio que falla |
| `secondary` | SC-010 con QM, IM, EX e intervalos |
| `robustness` | Lo mismo con el segundo modelo, sin veredicto |
