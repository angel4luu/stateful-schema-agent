# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261203-103152_A-min_train_s2026` · B `20261203-114448_A-min-estado_train_s2026`

Razón de tokens B/A 0.3605 [IC 95 %: 0.3551; 0.3665] · ΔEX t ≥ 2 -1.08 pp [-2.93; +0.71]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 1785 | 64.4 % | 64.3 % | 91 / 89 | -2 |
| Falta una tabla | 59 | 52.5 % | 22.0 % | 18 / 0 | -18 |
| Todos | 1844 | 64.0 % | 62.9 % | 109 / 89 | -20 |

Perdidos: 109 (18 con tabla ausente); error de B {'ok': 102, 'no_such_column': 7}; con tabla ausente {'no_such_column': 7, 'ok': 11}; motivo final {'first_ok': 79, 'no_change': 23, 'corrected': 5, 'kept_first_corrected_empty': 1, 'kept_first_corrected_unparsable': 1}; respaldo de esquema completo {'False': 109}.
Errores de ejecución (todos los turnos): A {'ok': 2655, 'no_such_column': 2, 'no_such_table': 2}; B {'ok': 2642, 'no_such_column': 15, 'no_such_table': 2}.
Origen de las tablas ausentes: {'earlier_reference': 40, 'new_in_turn': 24}.
