# Ajuste por nivel de ampliación (005): n50

Muestra `s2_tuning_s2026_n225.json` · modelo `gemini-2.5-flash-lite` · ejecuciones: A0 `20261202-161655_A0_train_s2026`, C-min `20261202-163026_C-min_train_s2026`, A-min `20261202-164325_A-min_train_s2026`, A-min-estado `20261202-211612_A-min-estado_train_s2026`

| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | tokens de entrada/turno | USD/turno | llamadas/turno | turnos con distracción |
|---|---|---|---|---|---|---|---|
| A0 | 63.06 | 45.59 | 22.67 | 3870.3 | 0.000401 | 1.00 | 21 |
| C-min | 63.96 | 48.47 | 21.78 | 1633.3 | 0.000177 | 1.00 | 24 |
| A-min | 65.77 | 47.39 | 23.11 | 4196.0 | 0.000435 | 1.08 | 20 |
| A-min-estado | 66.13 | 50.81 | 24.00 | 1722.1 | 0.000187 | 1.08 | 24 |

Razón de tokens (A-min-estado / A-min): 0.4104 [IC 95 %: 0.4007; 0.4204] · reducción 58.96 %
ΔEX t ≥ 2 (A-min-estado − A-min): +0.36 pp [-2.71; +3.44]
G1(b) de A-min-estado: 97.30 % · procedencia del estado: 100.00 % · FR-010: candidatos léxicos se mantienen
