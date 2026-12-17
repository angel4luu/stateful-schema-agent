# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175417_A-min-estado_train_s2026` · B `20261203-201715_A-min-estado-emb_train_s2026`

Razón de tokens B/A 1.3183 [IC 95 %: 1.2339; 1.4064] · ΔEX t ≥ 2 -1.62 pp [-4.15; +0.74]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 540 | 66.5 % | 65.2 % | 22 / 15 | -7 |
| Falta una tabla | 15 | 33.3 % | 20.0 % | 2 / 0 | -2 |
| Todos | 555 | 65.6 % | 64.0 % | 24 / 15 | -9 |

Perdidos: 24 (2 con tabla ausente); error de B {'ok': 22, 'no_such_column': 2}; con tabla ausente {'no_such_column': 2}; motivo final {'no_change': 3, 'first_ok': 19, 'kept_first_corrected_empty': 1, 'kept_first_corrected_unparsable': 1}; respaldo de esquema completo {'False': 24}.
Errores de ejecución (todos los turnos): A {'ok': 776, 'no_such_table': 1, 'no_such_column': 3}; B {'ok': 776, 'no_such_column': 4}.
Origen de las tablas ausentes: {'earlier_reference': 13, 'new_in_turn': 6}.
