# Ajuste por nivel de ampliación (005): n100

Muestra `s2_tuning_s2026_n225.json` · modelo `gemini-2.5-flash-lite` · ejecuciones: A0 `20261202-171828_A0_train_s2026`, C-min `20261202-173459_C-min_train_s2026`, A-min `20261202-175141_A-min_train_s2026`, A-min-estado `20261202-175417_A-min-estado_train_s2026`

| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | tokens de entrada/turno | USD/turno | llamadas/turno | turnos con distracción |
|---|---|---|---|---|---|---|---|
| A0 | 60.36 | 43.78 | 21.78 | 7909.8 | 0.000804 | 1.00 | 38 |
| C-min | 61.98 | 45.41 | 19.56 | 2937.8 | 0.000307 | 1.00 | 39 |
| A-min | 64.32 | 45.41 | 21.78 | 8734.7 | 0.000889 | 1.10 | 38 |
| A-min-estado | 65.59 | 48.47 | 20.89 | 3030.7 | 0.000318 | 1.08 | 41 |

Razón de tokens (A-min-estado / A-min): 0.3470 [IC 95 %: 0.3371; 0.3569] · reducción 65.30 %
ΔEX t ≥ 2 (A-min-estado − A-min): +1.26 pp [-1.82; +4.46]
G1(b) de A-min-estado: 96.94 % · procedencia del estado: 100.00 % · FR-010: candidatos léxicos se mantienen
