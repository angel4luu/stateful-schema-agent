# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175141_A-min_train_s2026` · B `20261203-234615_A-min-estado-col_train_s2026`

Razón de tokens B/A 0.4718 [IC 95 %: 0.4402; 0.5048] · ΔEX t ≥ 2 +1.62 pp [-1.40; +4.79]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 540 | 65.6 % | 67.2 % | 23 / 32 | +9 |
| Falta una tabla | 15 | 20.0 % | 20.0 % | 0 / 0 | +0 |
| Todos | 555 | 64.3 % | 65.9 % | 23 / 32 | +9 |

Perdidos: 23 (0 con tabla ausente); error de B {'ok': 23}; con tabla ausente {}; motivo final {'first_ok': 23}; respaldo de esquema completo {'False': 23}.
Errores de ejecución (todos los turnos): A {'ok': 769, 'ambiguous': 1, 'no_such_column': 10}; B {'ok': 775, 'ambiguous': 1, 'no_such_column': 4}.
Origen de las tablas ausentes: {'earlier_reference': 13, 'new_in_turn': 6}.
