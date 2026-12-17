# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175417_A-min-estado_train_s2026` · B `20261203-155004_A-min-estado-amp_train_s2026`

Razón de tokens B/A 1.1746 [IC 95 %: 1.1350; 1.2165] · ΔEX t ≥ 2 -2.34 pp [-4.82; +0.00]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 548 | 66.4 % | 63.9 % | 25 / 11 | -14 |
| Falta una tabla | 7 | 0.0 % | 14.3 % | 0 / 1 | +1 |
| Todos | 555 | 65.6 % | 63.2 % | 25 / 12 | -13 |

Perdidos: 25 (0 con tabla ausente); error de B {'ok': 23, 'other': 1, 'ambiguous': 1}; con tabla ausente {}; motivo final {'no_change': 4, 'first_ok': 18, 'kept_first_corrected_unparsable': 2, 'kept_first_corrected_empty': 1}; respaldo de esquema completo {'False': 25}.
Errores de ejecución (todos los turnos): A {'ok': 776, 'no_such_table': 1, 'no_such_column': 3}; B {'ok': 776, 'other': 1, 'no_such_column': 2, 'ambiguous': 1}.
Origen de las tablas ausentes: {'new_in_turn': 1, 'earlier_reference': 9}.
