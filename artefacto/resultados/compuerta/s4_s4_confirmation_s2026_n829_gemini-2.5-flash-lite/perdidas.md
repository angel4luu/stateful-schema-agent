# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-230656_A-min_train_s2026` · B `20261203-013051_A-min-estado_train_s2026`

Razón de tokens B/A 0.3886 [IC 95 %: 0.3826; 0.3953] · ΔEX t ≥ 2 -1.31 pp [-3.28; +0.66]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 1592 | 66.2 % | 66.5 % | 90 / 95 | +5 |
| Falta una tabla | 82 | 53.7 % | 20.7 % | 30 / 3 | -27 |
| Todos | 1674 | 65.6 % | 64.3 % | 120 / 98 | -22 |

Perdidos: 120 (30 con tabla ausente); error de B {'ok': 93, 'no_such_column': 27}; con tabla ausente {'ok': 7, 'no_such_column': 23}; motivo final {'first_ok': 79, 'no_change': 22, 'kept_first_corrected_empty': 4, 'corrected': 1, 'kept_first_corrected_unparsable': 14}; respaldo de esquema completo {'False': 120}.
Errores de ejecución (todos los turnos): A {'ok': 2483, 'no_such_column': 16, 'ambiguous': 1, 'no_such_table': 2, 'other': 1}; B {'ok': 2453, 'no_such_column': 46, 'no_such_table': 3, 'other': 1}.
Origen de las tablas ausentes: {'earlier_reference': 41, 'new_in_turn': 48}.
