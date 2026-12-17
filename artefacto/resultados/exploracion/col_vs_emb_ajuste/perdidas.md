# Análisis posterior de turnos perdidos (005, tras la compuerta; sin veredicto)

A `20261203-201715_A-min-estado-emb_train_s2026` · B `20261203-234615_A-min-estado-col_train_s2026`

Razón de tokens B/A 1.0314 [IC 95 %: 1.0132; 1.0534] · ΔEX t ≥ 2 +1.98 pp [-0.73; +4.84]

| Turnos t ≥ 2 | n | EX A | EX B | Perdidos / ganados | Neto |
|---|---|---|---|---|---|
| Subesquema completo | 540 | 65.2 % | 67.2 % | 18 / 29 | +11 |
| Falta una tabla | 15 | 20.0 % | 20.0 % | 0 / 0 | +0 |
| Todos | 555 | 64.0 % | 65.9 % | 18 / 29 | +11 |

Perdidos: 18 (0 con tabla ausente); error de B {'ok': 18}; con tabla ausente {}; motivo final {'first_ok': 17, 'no_change': 1}; respaldo de esquema completo {'False': 18}.
Errores de ejecución (todos los turnos): A {'ok': 776, 'no_such_column': 4}; B {'ok': 775, 'ambiguous': 1, 'no_such_column': 4}.
Origen de las tablas ausentes: {'earlier_reference': 13, 'new_in_turn': 6}.
