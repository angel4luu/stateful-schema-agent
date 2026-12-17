# Ajuste por nivel de ampliación (005): n20

Muestra `s2_tuning_s2026_n225.json` · modelo `gemini-2.5-flash-lite` · ejecuciones: A0 `20261202-214019_A0_train_s2026`, C-min `20261202-181554_C-min_train_s2026`, A-min `20261202-170319_A-min_train_s2026`, A-min-estado `20261202-215402_A-min-estado_train_s2026`

| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | tokens de entrada/turno | USD/turno | llamadas/turno | turnos con distracción |
|---|---|---|---|---|---|---|---|
| A0 | 61.44 | 44.32 | 20.00 | 1592.4 | 0.000173 | 1.00 | 28 |
| C-min | 63.78 | 49.55 | 21.78 | 897.0 | 0.000103 | 1.00 | 23 |
| A-min | 64.50 | 46.31 | 20.89 | 1742.3 | 0.000190 | 1.09 | 25 |
| A-min-estado | 65.41 | 50.99 | 22.22 | 971.0 | 0.000112 | 1.08 | 19 |

Razón de tokens (A-min-estado / A-min): 0.5573 [IC 95 %: 0.5455; 0.5695] · reducción 44.27 %
ΔEX t ≥ 2 (A-min-estado − A-min): +0.90 pp [-2.28; +4.12]
G1(b) de A-min-estado: 98.02 % · procedencia del estado: 100.00 % · FR-010: candidatos léxicos se mantienen
