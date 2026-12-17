# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175141_A-min_train_s2026` · B `20261202-175417_A-min-estado_train_s2026`

Razón de tokens B/A 0.3470 [IC 95 %: 0.3371; 0.3569] · ΔEX t ≥ 2 +1.26 pp [-1.82; +4.46]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 538 | 65.2 % | 66.7 % | 26 / 34 | +8 |
| Falta una tabla | 17 | 35.3 % | 29.4 % | 1 / 0 | -1 |
| Todos | 555 | 64.3 % | 65.6 % | 27 / 34 | +7 |

Perdidos: 27 (1 con tabla ausente); error de B {'no_such_column': 2, 'ok': 24, 'no_such_table': 1}; con tabla ausente {'no_such_table': 1}; motivo final {'no_change': 3, 'first_ok': 23, 'kept_first_corrected_unparsable': 1}; respaldo de esquema completo {'False': 27}.
Errores de ejecución (todos los turnos): A {'ok': 769, 'ambiguous': 1, 'no_such_column': 10}; B {'ok': 776, 'no_such_table': 1, 'no_such_column': 3}.
Origen de las tablas ausentes: {'new_in_turn': 8, 'earlier_reference': 12}.
