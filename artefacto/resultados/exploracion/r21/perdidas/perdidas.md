# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261204-141158_A-min_train_s2026` · B `20261206-173146_A-min-estado-col_train_s2026`

Razón de tokens B/A 0.5098 [IC 95 %: 0.4887; 0.5314] · ΔEX t ≥ 2 +1.14 pp [-0.27; +2.55]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 2166 | 64.2 % | 65.4 % | 81 / 108 | +27 |
| Falta una tabla | 21 | 38.1 % | 28.6 % | 2 / 0 | -2 |
| Todos | 2187 | 63.9 % | 65.1 % | 83 / 108 | +25 |

Perdidos: 83 (2 con tabla ausente); error de B {'ok': 82, 'no_such_column': 1}; con tabla ausente {'ok': 2}; motivo final {'first_ok': 80, 'kept_first_corrected_unparsable': 1, 'no_change': 2}; respaldo de esquema completo {'False': 83}.
Errores de ejecución (todos los turnos): A {'ok': 3068, 'no_such_table': 7, 'no_such_column': 11, 'other': 1}; B {'ok': 3072, 'no_such_table': 6, 'no_such_column': 8, 'other': 1}.
Origen de las tablas ausentes: {'new_in_turn': 8, 'earlier_reference': 15}.
