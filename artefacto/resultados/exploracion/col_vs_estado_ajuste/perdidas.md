# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175417_A-min-estado_train_s2026` · B `20261203-234615_A-min-estado-col_train_s2026`

Razón de tokens B/A 1.3597 [IC 95 %: 1.2730; 1.4503] · ΔEX t ≥ 2 +0.36 pp [-2.73; +3.45]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 540 | 66.5 % | 67.2 % | 24 / 28 | +4 |
| Falta una tabla | 15 | 33.3 % | 20.0 % | 2 / 0 | -2 |
| Todos | 555 | 65.6 % | 65.9 % | 26 / 28 | +2 |

Perdidos: 26 (2 con tabla ausente); error de B {'ok': 24, 'no_such_column': 2}; con tabla ausente {'no_such_column': 2}; motivo final {'no_change': 3, 'first_ok': 21, 'kept_first_corrected_empty': 1, 'kept_first_corrected_unparsable': 1}; respaldo de esquema completo {'False': 26}.
Errores de ejecución (todos los turnos): A {'ok': 776, 'no_such_table': 1, 'no_such_column': 3}; B {'ok': 775, 'ambiguous': 1, 'no_such_column': 4}.
Origen de las tablas ausentes: {'earlier_reference': 13, 'new_in_turn': 6}.
