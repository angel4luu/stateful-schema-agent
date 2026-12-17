# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261203-103152_A-min_train_s2026` · B `20261203-125728_A-min-estado-esq_train_s2026`

Razón de tokens B/A 0.4172 [IC 95 %: 0.4074; 0.4273] · ΔEX t ≥ 2 -0.38 pp [-2.10; +1.31]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 1792 | 64.3 % | 64.3 % | 87 / 87 | +0 |
| Falta una tabla | 52 | 51.9 % | 38.5 % | 8 / 1 | -7 |
| Todos | 1844 | 64.0 % | 63.6 % | 95 / 88 | -7 |

Perdidos: 95 (8 con tabla ausente); error de B {'ok': 94, 'no_such_column': 1}; con tabla ausente {'ok': 7, 'no_such_column': 1}; motivo final {'first_ok': 77, 'no_change': 15, 'corrected': 1, 'kept_first_corrected_empty': 1, 'kept_first_corrected_unparsable': 1}; respaldo de esquema completo {'False': 95}.
Errores de ejecución (todos los turnos): A {'ok': 2655, 'no_such_column': 2, 'no_such_table': 2}; B {'ok': 2653, 'no_such_column': 4, 'no_such_table': 2}.
Origen de las tablas ausentes: {'earlier_reference': 33, 'new_in_turn': 23}.
