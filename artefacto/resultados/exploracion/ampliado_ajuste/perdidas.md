# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175141_A-min_train_s2026` · B `20261203-155004_A-min-estado-amp_train_s2026`

Razón de tokens B/A 0.4076 [IC 95 %: 0.3918; 0.4238] · ΔEX t ≥ 2 -1.08 pp [-4.37; +2.22]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 548 | 65.0 % | 63.9 % | 35 / 29 | -6 |
| Falta una tabla | 7 | 14.3 % | 14.3 % | 0 / 0 | +0 |
| Todos | 555 | 64.3 % | 63.2 % | 35 / 29 | -6 |

Perdidos: 35 (0 con tabla ausente); error de B {'ok': 33, 'no_such_column': 1, 'other': 1}; con tabla ausente {}; motivo final {'first_ok': 30, 'no_change': 4, 'kept_first_corrected_unparsable': 1}; respaldo de esquema completo {'False': 35}.
Errores de ejecución (todos los turnos): A {'ok': 769, 'ambiguous': 1, 'no_such_column': 10}; B {'ok': 776, 'other': 1, 'no_such_column': 2, 'ambiguous': 1}.
Origen de las tablas ausentes: {'new_in_turn': 1, 'earlier_reference': 9}.
