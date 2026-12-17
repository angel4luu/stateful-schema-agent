# Ajuste de ejemplos resueltos (007)

Exploratorio; sin veredicto.

Muestra `s2_tuning_s2026_n225.json` (SHA-256 `99f65b186e83922a3f43c444b232402110423492ca635a38ab5741aff0db482b`); modelo `gemini-2.5-flash-lite`; nivel `n100` (tables SHA-256 `d063ea1bc78323958d50f869a46dea03988d0c7a4f8534c463dc430335127056`).

| Configuración | EX t ≥ 2 | QM t ≥ 2 | IM | entrada/turno | salida/turno | llamadas/turno | latencia s/turno | USD/turno | selección % | valores % | literales sustituidos | recuperaciones cortas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A-min-estado-col | 65.95 | 49.37 | 22.22 | 4120.93 | 41.38 | 1.17 | 0.7597 | 0.000429 | 13.87 | 0.54 | 0 | 0 |
| A-min-estado-col-ej1 | 63.60 | 48.47 | 22.67 | 4560.74 | 40.96 | 1.19 | 0.7703 | 0.000472 | 14.77 | 0.36 | 0 | 0 |
| A-min-estado-col-ej2 | 60.36 | 45.23 | 23.11 | 4937.36 | 42.59 | 1.20 | 0.8353 | 0.000511 | 15.68 | 0.90 | 0 | 0 |
| A-min-estado-col-ej3 | 64.50 | 49.55 | 22.67 | 4465.27 | 39.31 | 1.18 | 0.8190 | 0.000462 | 14.77 | 0.36 | 0 | 0 |

## Literales sustituidos por etapa

- A-min-estado-col: {}.
- A-min-estado-col-ej1: {}.
- A-min-estado-col-ej2: {}.
- A-min-estado-col-ej3: {}.

## EX por posición

- A-min-estado-col: 1: 79.56 % (n=225), 2: 69.78 % (n=225), 3: 67.11 % (n=225), 4: 56.31 % (n=103), ≥5: 0.00 % (n=2)
- A-min-estado-col-ej1: 1: 76.89 % (n=225), 2: 63.56 % (n=225), 3: 67.11 % (n=225), 4: 57.28 % (n=103), ≥5: 0.00 % (n=2)
- A-min-estado-col-ej2: 1: 76.44 % (n=225), 2: 60.44 % (n=225), 3: 63.11 % (n=225), 4: 55.34 % (n=103), ≥5: 0.00 % (n=2)
- A-min-estado-col-ej3: 1: 76.89 % (n=225), 2: 64.89 % (n=225), 3: 67.11 % (n=225), 4: 59.22 % (n=103), ≥5: 0.00 % (n=2)

## Pares

- A-min-estado-col:variant:V1 (variant): ΔEX t ≥ 2 -2.34 pp (IC 95 % -6.43; +1.78); n=225; `20261203-234615_A-min-estado-col_train_s2026` → `20261209-104114_A-min-estado-col-ej1_train_s2026`.
- A-min-estado-col:variant:V2 (variant): ΔEX t ≥ 2 -5.59 pp (IC 95 % -9.80; -1.43); n=225; `20261203-234615_A-min-estado-col_train_s2026` → `20261209-110803_A-min-estado-col-ej2_train_s2026`.
- A-min-estado-col:variant:V3 (variant): ΔEX t ≥ 2 -1.44 pp (IC 95 % -5.49; +2.74); n=225; `20261203-234615_A-min-estado-col_train_s2026` → `20261209-114205_A-min-estado-col-ej3_train_s2026`.

Variante elegida: V3 (A-min-estado-col-ej3).
Búsqueda de valores: sin_medir.
