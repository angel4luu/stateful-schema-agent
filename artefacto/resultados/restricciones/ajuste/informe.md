# Ajuste de restricciones heredadas (006)

Exploratorio; sin veredicto.

Muestra `s2_tuning_s2026_n225.json` (SHA-256 `99f65b186e83922a3f43c444b232402110423492ca635a38ab5741aff0db482b`); modelo `gemini-2.5-flash-lite`; nivel `n100` (tables SHA-256 `d063ea1bc78323958d50f869a46dea03988d0c7a4f8534c463dc430335127056`).

| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | entrada/turno | salida/turno | llamadas/turno | latencia s/turno | USD/turno | aplicación % | fallo % | sobra % | omite % | unión % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A-min-estado-col | 65.95 | 49.37 | 22.22 | 4120.93 | 41.38 | 1.17 | 0.7597 | 0.000429 | 0.00 | 0.00 | 9.55 | 3.96 | 11.35 |
| A-min-estado-col-r1 | 61.98 | 46.49 | 20.44 | 4434.32 | 62.48 | 1.89 | 1.0439 | 0.000468 | 94.77 | 4.86 | 9.37 | 4.14 | 10.99 |
| A-min-estado-col-r2 | 50.63 | 36.76 | 15.11 | 5601.83 | 266.81 | 1.34 | 1.3367 | 0.000667 | 96.40 | 48.29 | 9.55 | 4.86 | 12.25 |
| A-min-estado-col-r3 | 62.16 | 46.49 | 19.56 | 4392.06 | 62.32 | 1.89 | 1.1529 | 0.000464 | 96.04 | 3.60 | 9.37 | 4.68 | 11.53 |

## EX por posición

- A-min-estado-col: 1: 79.56 % (n=225), 2: 69.78 % (n=225), 3: 67.11 % (n=225), 4: 56.31 % (n=103), ≥5: 0.00 % (n=2)
- A-min-estado-col-r1: 1: 79.56 % (n=225), 2: 64.00 % (n=225), 3: 62.67 % (n=225), 4: 57.28 % (n=103), ≥5: 0.00 % (n=2)
- A-min-estado-col-r2: 1: 79.56 % (n=225), 2: 57.78 % (n=225), 3: 48.89 % (n=225), 4: 39.81 % (n=103), ≥5: 0.00 % (n=2)
- A-min-estado-col-r3: 1: 79.56 % (n=225), 2: 65.33 % (n=225), 3: 63.11 % (n=225), 4: 54.37 % (n=103), ≥5: 0.00 % (n=2)

## Pares

- A-min-estado-col:r1: ΔEX t ≥ 2 -3.96 pp (IC 95 % -7.55; -0.55); n=225; `20261203-234615_A-min-estado-col_train_s2026` → `20261209-002631_A-min-estado-col-r1_train_s2026`.
- A-min-estado-col:r2: ΔEX t ≥ 2 -15.32 pp (IC 95 % -20.40; -10.31); n=225; `20261203-234615_A-min-estado-col_train_s2026` → `20261208-234111_A-min-estado-col-r2_train_s2026`.
- A-min-estado-col:r3: ΔEX t ≥ 2 -3.78 pp (IC 95 % -7.69; -0.18); n=225; `20261203-234615_A-min-estado-col_train_s2026` → `20261209-015007_A-min-estado-col-r3_train_s2026`.

Variante elegida: V3 (A-min-estado-col-r3).
