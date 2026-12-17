# Estimación del diseño 2 × 2 (004)

Muestra `s2_tuning_s2026_n225.json` · modelo `gemini-2.5-flash-lite` · ejecuciones: A0 `20261202-102726_A0_train_s2026`, C-min `20261202-104220_C-min_train_s2026`, A-min `20261202-105516_A-min_train_s2026`, A-min-estado `20261202-111324_A-min-estado_train_s2026`

| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | EX t=2 | EX t=3 | EX t≥4 | USD/turno | llamadas/turno |
|---|---|---|---|---|---|---|---|---|
| A0 | 64.68 | 45.23 | 21.78 | 68.89 | 65.78 | 53.33 | 0.000067 | 1.00 |
| C-min | 65.59 | 49.37 | 21.78 | 68.00 | 68.00 | 55.24 | 0.000068 | 1.00 |
| A-min | 66.13 | 46.13 | 22.22 | 70.22 | 66.67 | 56.19 | 0.000072 | 1.06 |
| A-min-estado | 67.57 | 50.81 | 22.67 | 70.22 | 69.33 | 58.10 | 0.000073 | 1.06 |

| Efecto (EX t ≥ 2, pp) | Diferencia | IC 95 % |
|---|---|---|
| Agente: A-min − A0 | +1.44 | [+0.18; +2.94] |
| Estado dentro del agente: A-min-estado − A-min | +1.44 | [-1.99; +4.80] |
| Estado en una llamada (referencia): C-min − A0 | +0.90 | [-2.38; +4.25] |
| Interacción (diferencia de diferencias) | +0.54 | [-0.73; +1.97] |

Regla de rescate (≥ +4.0 pp y límite inferior > 0): **no activar**
G1(b) de A-min-estado: 98.74 % · procedencia del estado: 100.00 %
Correcciones de A-min: 5.90 % de los turnos; cambian el SQL 0.90 %; incorrecto→correcto 4, correcto→incorrecto 0
Correcciones de A-min-estado: 5.77 % de los turnos; cambian el SQL 1.15 %; incorrecto→correcto 6, correcto→incorrecto 0
