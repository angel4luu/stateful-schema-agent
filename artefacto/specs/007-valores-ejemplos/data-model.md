# Data Model: 007-valores-ejemplos

## BankItem (ejemplo del banco)

| Campo            | Tipo          | Regla                                                      |
|------------------|---------------|------------------------------------------------------------|
| `dialogue_index` | int           | Índice en SParC *train*; nunca en la muestra de ajuste     |
| `turn`           | int ≥ 1       | Grupo: primeros turnos (1) o seguimientos (≥ 2)            |
| `db_id`          | str           | Se excluye si coincide con la base del turno (FR-002)      |
| `question`       | str           | Pregunta de SParC                                          |
| `sql`            | str           | SQL de referencia de SParC                                 |
| `prev_question`  | str \| None   | Obligatorio si `turn ≥ 2`                                  |
| `prev_sql`       | str \| None   | Obligatorio si `turn ≥ 2`                                  |

Banco: lista ordenada por (diálogo, turno); `bank_sha256` = huella de los pares (diálogo, turno).

## Retrieval (recuperación de un turno)

| Campo       | Tipo                         | Regla                                                       |
|-------------|------------------------------|-------------------------------------------------------------|
| `variant`   | V1 \| V2 \| V3               | Fija k y el texto de consulta (R2)                          |
| `group`     | `first` \| `followup`        | `first` si el turno es 1                                    |
| `items`     | lista de (diálogo, turno, base, coseno) | Longitud ≤ k; ninguna base igual a la del turno  |
| `short`     | bool                         | Verdadero si hubo menos de k candidatos                     |

## ValueFix (corrección de un literal)

| Campo      | Tipo  | Regla                                                                                     |
|------------|-------|-------------------------------------------------------------------------------------------|
| `stage`    | `generation` \| `correction` | Paso en el que se aplicó (R5)                                   |
| `column`   | str   | `tabla.columna` resuelta                                                                  |
| `literal`  | str   | Literal original                                                                          |
| `value`    | str \| None | Valor sustituido                                                                     |
| `status`   | `exact` \| `replaced` \| `ambiguous` \| `no_match` \| `no_table` \| `unparseable` | R4 |

## Registro por turno (`details.fewshot`)

`variant`, `k`, `bank_sha256`, `retrieval`, `value_fixes`, `latency_ms` (recuperación y búsqueda de valores). Las
llamadas, *tokens*, coste y latencia del turno siguen en el registro del arnés (FR-009).

## Informe de ajuste y de la compuerta

Por configuración: EX en t ≥ 2, QM, IM, EX por posición del turno (1, 2, 3, 4, ≥ 5), *tokens* de entrada y salida,
llamadas, latencia y coste por turno, proporción de turnos t ≥ 2 con EX = 0 y error de selección o de valores
(`errors.py`), literales sustituidos y recuperaciones cortas. Por par: ΔEX en t ≥ 2 con IC 95 % (*bootstrap* pareado
por diálogo, 10 000 remuestras, semilla 2026) y razón de *tokens* de entrada Ag+E2/Ag (FR-012). Ajuste: variante
elegida (FR-008) y decisión sobre la búsqueda de valores (Q1). Compuerta: cada criterio de FR-017 con su resultado y el
veredicto (`supera`, `no_supera`). Solo agregados de CoSQL.

## Estados del sprint

```text
ajuste V1–V3 ─┬─ ΔEX ≤ 0 → decisión de la autora (R8 de 006) ─┬─ cierre negativo (sin compuerta)
              │                                               └─ compuerta n = 1018
              └─ ΔEX > 0 → búsqueda de valores → Ag → potencia → registro previo → compuerta → veredicto
```
