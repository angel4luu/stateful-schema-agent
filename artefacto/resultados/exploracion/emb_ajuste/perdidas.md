# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261202-175141_A-min_train_s2026` · B `20261203-201715_A-min-estado-emb_train_s2026`

Razón de tokens B/A 0.4574 [IC 95 %: 0.4268; 0.4898] · ΔEX t ≥ 2 -0.36 pp [-3.16; +2.57]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 540 | 65.6 % | 65.2 % | 29 / 27 | -2 |
| Falta una tabla | 15 | 20.0 % | 20.0 % | 0 / 0 | +0 |
| Todos | 555 | 64.3 % | 64.0 % | 29 / 27 | -2 |

Perdidos: 29 (0 con tabla ausente); error de B {'ok': 29}; con tabla ausente {}; motivo final {'first_ok': 29}; respaldo de esquema completo {'False': 29}.
Errores de ejecución (todos los turnos): A {'ok': 769, 'ambiguous': 1, 'no_such_column': 10}; B {'ok': 776, 'no_such_column': 4}.
Origen de las tablas ausentes: {'earlier_reference': 13, 'new_in_turn': 6}.
