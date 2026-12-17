# Data Model: Esquemas grandes (005)

Entidades nuevas; las de 002–004 (`Dialogue`, `TurnRecord`, `DbSchema`, `SchemaState`, `AgenticTurn`, `Interval`) se
reutilizan sin cambios. Todas son `dataclass(frozen=True, slots=True)` con `to_dict()`.

## Level (StrEnum)

`original` | `n20` | `n50` | `n100`. `total_tables(level)` → 20, 50, 100 (`original`: sin ampliar). La raíz de datos
de un nivel es `datos_externos/sparc_ampliado/<nivel>/` (`original`: la copia de SParC).

## DistractorPlan

| Campo        | Tipo                          | Regla                                                                  |
|--------------|-------------------------------|------------------------------------------------------------------------|
| `target`     | `str`                         | `db_id` destino                                                        |
| `seed`       | `int`                         | 2026                                                                   |
| `pool`       | `tuple[str, ...]`             | Bases de los grupos de ajuste y confirmación, sin el destino ni rescate |
| `order`      | `tuple[tuple[str, str], ...]` | (base origen, tabla) en orden anidado; no depende del nivel            |

`take(level)` devuelve el prefijo de `order` que completa `total_tables(level)` con las originales; si la base ya
alcanza el total, vacío.

## EnlargedDb (manifiesto por base y nivel)

| Campo              | Tipo                  | Regla                                                         |
|--------------------|-----------------------|---------------------------------------------------------------|
| `db_id`, `level`   | `str`, `Level`        |                                                               |
| `original_tables`  | `int`                 |                                                               |
| `added`            | `tuple[str, ...]`     | Nombres `<origen>__<tabla>`, únicos, sin colisión con originales |
| `truncated`        | `tuple[str, ...]`     | Tablas copiadas con el tope de 10 000 filas                   |
| `columns_total`    | `int`                 |                                                               |
| `sqlite_sha256`    | `str`                 | Huella de la base escrita                                     |

El manifiesto del nivel reúne todas las bases y la huella de su `tables.json`; se versiona en
`resultados/ampliacion/<nivel>/manifiesto.json`.

## GoldCheckReport

`level`, `turns_checked`, `mismatches` (debe ser 0), `errors_original`, `errors_enlarged`, `sample_paths`; sin filas.

## TurnRecord (ampliación de `details`)

`details["schema_size"] = {"tables": int, "columns": int}` del esquema que recibió la generación (completo o subesquema).
Los *tokens* de entrada y salida por turno ya están en el registro (002).

## ScaleEstimate (por nivel)

| Campo              | Contenido                                                                                   |
|--------------------|---------------------------------------------------------------------------------------------|
| `level`, `sample`  | Nivel, ruta y huella de la muestra                                                          |
| `metrics[config]`  | EX t ≥ 2, QM, IM, coste y llamadas por turno, *tokens* de entrada por turno, tasa de corrección, turnos con distracciones |
| `token_ratio`      | r = Σ tokens(A-min + estado) / Σ tokens(A-min), con `Interval` al 95 %                      |
| `ex_diff`          | ΔEX t ≥ 2 (A-min + estado − A-min) con `Interval`, en el mismo remuestreo                   |
| `g1b`, `provenance`| Recuerdo del subesquema y procedencia del estado (de 003/004)                               |
| `fr010`            | Recuerdo < 95 % en algún nivel → iteración autorizada (sí/no)                               |

## Preregistro y EfficiencyGateReport

Registro previo (`preregistro.md`, commit previo): nivel `n100`, δ = 2 pp, reducción mínima 30 % (`r_sup < 0,70`), n,
semilla, muestra, umbrales de G1(b) (≥ 95 %) y procedencia (100 %). El informe da cada criterio con su valor y
resultado y el veredicto (`pass` | `fail`), sin segunda ronda.

## Provenance (EHR-SeqSQL)

`source_url`, `retrieved_at`, `files` (nombre y SHA-256), `excluded_turns` (sin referencia o sin respuesta),
`parser_rate`. Junto al resumen agregado por configuración (EX, *tokens* por turno, con intervalo) es lo único que se
versiona.
