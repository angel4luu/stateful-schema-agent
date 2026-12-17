# Arreglos fuera de línea más allá de la búsqueda exacta de valores (análisis E, versión de Claude Code)

Análisis *post hoc* y exploratorio, sin llamadas al modelo. `ag` y `base`: muestra de ajuste (SParC *train*, 780 turnos); `g_ag` y `g_e2`: R21 (CoSQL *train*, 3087 turnos; solo agregados). Umbrales fijados de antemano. IC del 95 % por *bootstrap* pareado por diálogo.

- V0: búsqueda exacta (insensible a mayúsculas). V1: V0 + contención (único valor de la columna que contiene el literal o está contenido en él). V2: V0 + similitud (único mejor valor con razón de `difflib` ≥ 0,85). V3: V1 y luego V2. V4: V3 también en patrones `LIKE`.
- R0: respaldo por cero filas como está. R1: sin respaldo por vacío. R2: respaldo, pero se conserva el primer intento si el SQL del esquema completo también queda vacío o falla. R3: respaldo solo si el primer intento tiene un literal que V0 no encontró. Todas sobre V0.

## Confianza por arreglo (criterios fijados de antemano)

| Arreglo | Medido frente a | Sin pérdidas en ninguna ejecución | IC inferior > 0 en `g_e2` | Pérdidas ≤ ¼ de victorias | ΔEX t ≥ 2 ≥ 0 en las cuatro | Confianza |
|---|---|---|---|---|---|---|
| V0 | ejecución guardada | no | sí | sí | sí | media |
| V1 | V0 | no | sí | sí | sí | media |
| V2 | V0 | no | sí | sí | sí | media |
| V3 | V0 | no | sí | sí | sí | media |
| V4 | V0 | no | sí | sí | sí | media |
| R0 | ejecución guardada | no | sí | sí | sí | media |
| R1 | R0 | no | no | no | no | baja |
| R2 | R0 | sí | no | sí | sí | media |
| R3 | R0 | no | no | no | no | baja |

## Arreglos de valores sobre el SQL final

| Ejecución | Arreglo | ΔEX t ≥ 2 frente al guardado (IC) | Victorias / pérdidas | Frente a V0: ΔEX t ≥ 2 (IC) | Frente a V0: victorias / pérdidas | Sustituciones flexibles (contención / similitud / LIKE) |
|---|---|---:|---:|---:|---:|---:|
| ag | V0 | +0.00 (+0.00; +0.00) | 0 / 0 | — | — | 0 / 0 / 0 |
| ag | V1 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 | 7 / 0 / 0 |
| ag | V2 | +0.00 (+0.00; +0.00) | 0 / 0 | +0.00 (+0.00; +0.00) | 0 / 0 | 0 / 5 / 0 |
| ag | V3 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 | 7 / 1 / 0 |
| ag | V4 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 | 7 / 1 / 0 |
| base | V0 | +0.00 (+0.00; +0.00) | 0 / 0 | — | — | 0 / 0 / 0 |
| base | V1 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 | 6 / 0 / 0 |
| base | V2 | +0.00 (+0.00; +0.00) | 0 / 0 | +0.00 (+0.00; +0.00) | 0 / 0 | 0 / 3 / 0 |
| base | V3 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 | 6 / 0 / 0 |
| base | V4 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 | 6 / 0 / 0 |
| g_ag | V0 | +2.06 (+1.35; +2.81) | 62 / 1 | — | — | 0 / 0 / 0 |
| g_ag | V1 | +3.98 (+2.89; +5.10) | 117 / 4 | +1.92 (+1.12; +2.79) | 55 / 3 | 75 / 0 / 0 |
| g_ag | V2 | +2.79 (+1.99; +3.63) | 81 / 2 | +0.73 (+0.36; +1.15) | 20 / 2 | 0 / 25 / 0 |
| g_ag | V3 | +4.34 (+3.23; +5.50) | 127 / 5 | +2.29 (+1.44; +3.19) | 66 / 5 | 75 / 14 / 0 |
| g_ag | V4 | +4.34 (+3.23; +5.50) | 127 / 5 | +2.29 (+1.44; +3.19) | 66 / 5 | 75 / 14 / 2 |
| g_e2 | V0 | +1.97 (+1.29; +2.69) | 59 / 0 | — | — | 0 / 0 / 0 |
| g_e2 | V1 | +3.75 (+2.69; +4.87) | 112 / 4 | +1.78 (+1.00; +2.65) | 53 / 4 | 73 / 0 / 0 |
| g_e2 | V2 | +2.56 (+1.81; +3.36) | 75 / 1 | +0.59 (+0.27; +0.99) | 17 / 2 | 0 / 23 / 0 |
| g_e2 | V3 | +4.02 (+2.95; +5.16) | 120 / 5 | +2.06 (+1.22; +2.97) | 62 / 6 | 73 / 13 / 0 |
| g_e2 | V4 | +4.02 (+2.95; +5.16) | 120 / 5 | +2.06 (+1.22; +2.97) | 62 / 6 | 73 / 13 / 2 |

## Arreglos de valores en su punto del flujo

| Ejecución | Arreglo | ΔEX t ≥ 2 frente al guardado (IC) | Victorias / pérdidas | Frente a V0: ΔEX t ≥ 2 (IC) | Frente a V0: victorias / pérdidas |
|---|---|---:|---:|---:|---:|
| ag | V0 | +0.00 (+0.00; +0.00) | 0 / 0 | — | — |
| ag | V1 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 |
| ag | V2 | +0.00 (+0.00; +0.00) | 0 / 0 | +0.00 (+0.00; +0.00) | 0 / 0 |
| ag | V3 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 |
| ag | V4 | +0.36 (+0.00; +1.10) | 2 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 |
| base | V0 | +0.18 (+0.00; +0.55) | 1 / 0 | — | — |
| base | V1 | +0.54 (+0.00; +1.45) | 3 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 |
| base | V2 | +0.18 (+0.00; +0.55) | 1 / 0 | +0.00 (+0.00; +0.00) | 0 / 0 |
| base | V3 | +0.54 (+0.00; +1.45) | 3 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 |
| base | V4 | +0.54 (+0.00; +1.45) | 3 / 0 | +0.36 (+0.00; +1.10) | 2 / 0 |
| g_ag | V0 | +2.01 (+1.30; +2.77) | 62 / 2 | — | — |
| g_ag | V1 | +3.93 (+2.84; +5.06) | 117 / 5 | +1.92 (+1.12; +2.79) | 55 / 3 |
| g_ag | V2 | +2.74 (+1.94; +3.58) | 81 / 3 | +0.73 (+0.36; +1.15) | 20 / 2 |
| g_ag | V3 | +4.30 (+3.18; +5.47) | 127 / 6 | +2.29 (+1.44; +3.19) | 66 / 5 |
| g_ag | V4 | +4.30 (+3.18; +5.47) | 127 / 6 | +2.29 (+1.44; +3.19) | 66 / 5 |
| g_e2 | V0 | +2.06 (+1.34; +2.83) | 63 / 2 | — | — |
| g_e2 | V1 | +3.75 (+2.68; +4.89) | 115 / 7 | +1.69 (+0.91; +2.55) | 52 / 5 |
| g_e2 | V2 | +2.61 (+1.82; +3.45) | 79 / 4 | +0.55 (+0.18; +0.95) | 17 / 3 |
| g_e2 | V3 | +4.02 (+2.93; +5.17) | 123 / 8 | +1.97 (+1.14; +2.87) | 61 / 7 |
| g_e2 | V4 | +4.02 (+2.93; +5.17) | 123 / 8 | +1.97 (+1.14; +2.87) | 61 / 7 |

## Reglas del respaldo por cero filas (con V0)

| Ejecución | Regla | ΔEX t ≥ 2 frente al guardado (IC) | Frente a R0: ΔEX t ≥ 2 (IC) | Frente a R0: victorias / pérdidas | Llamadas por turno | Tokens de entrada frente al guardado |
|---|---|---:|---:|---:|---:|---:|
| ag | R0 | +0.00 (+0.00; +0.00) | — | — | 1.101 | -0.11 % |
| ag | R1 | +0.00 (+0.00; +0.00) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.101 | -0.11 % |
| ag | R2 | +0.00 (+0.00; +0.00) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.101 | -0.11 % |
| ag | R3 | +0.00 (+0.00; +0.00) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.101 | -0.11 % |
| base | R0 | +0.18 (+0.00; +0.55) | — | — | 1.168 | -0.48 % |
| base | R1 | -0.90 (-1.99; +0.00) | -1.08 (-2.15; -0.18) | 1 / 7 | 1.046 | -24.20 % |
| base | R2 | +0.18 (+0.00; +0.55) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.168 | -0.48 % |
| base | R3 | -0.36 (-1.27; +0.53) | -0.54 (-1.41; +0.18) | 1 / 4 | 1.091 | -15.48 % |
| g_ag | R0 | +2.01 (+1.30; +2.77) | — | — | 1.102 | -1.80 % |
| g_ag | R1 | +2.01 (+1.30; +2.77) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.102 | -1.80 % |
| g_ag | R2 | +2.01 (+1.30; +2.77) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.102 | -1.80 % |
| g_ag | R3 | +2.01 (+1.30; +2.77) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.102 | -1.80 % |
| g_e2 | R0 | +2.06 (+1.34; +2.83) | — | — | 1.18 | -6.07 % |
| g_e2 | R1 | +0.82 (-0.05; +1.71) | -1.23 (-1.74; -0.77) | 1 / 29 | 1.029 | -32.57 % |
| g_e2 | R2 | +2.06 (+1.34; +2.83) | +0.00 (+0.00; +0.00) | 0 / 0 | 1.18 | -6.07 % |
| g_e2 | R3 | +1.42 (+0.60; +2.26) | -0.64 (-1.02; -0.28) | 1 / 15 | 1.124 | -15.82 % |

**Casos de `ag`, V1 frente a V0 (hasta 10).**

- Diálogo 2120, turno 3 (victoria): «What are the store names of the Hafizabad District?». district.District_name: 'Hafizabad' → 'Hafizabad District' (contencion).
- Diálogo 2120, turno 4 (victoria): «What about the store names of the Khanewal District?». district.District_name: 'Khanewal' → 'Khanewal District' (contencion).

**Casos de `ag`, V3 frente a V0 (hasta 10).**

- Diálogo 2120, turno 3 (victoria): «What are the store names of the Hafizabad District?». district.District_name: 'Hafizabad' → 'Hafizabad District' (contencion).
- Diálogo 2120, turno 4 (victoria): «What about the store names of the Khanewal District?». district.District_name: 'Khanewal' → 'Khanewal District' (contencion).

**Casos de `ag`, V4 frente a V0 (hasta 10).**

- Diálogo 2120, turno 3 (victoria): «What are the store names of the Hafizabad District?». district.District_name: 'Hafizabad' → 'Hafizabad District' (contencion).
- Diálogo 2120, turno 4 (victoria): «What about the store names of the Khanewal District?». district.District_name: 'Khanewal' → 'Khanewal District' (contencion).

**Casos de `base`, V1 frente a V0 (hasta 10).**

- Diálogo 2120, turno 3 (victoria): «What are the store names of the Hafizabad District?». district.District_name: 'Hafizabad' → 'Hafizabad District' (contencion).
- Diálogo 2120, turno 4 (victoria): «What about the store names of the Khanewal District?». district.District_name: 'Khanewal' → 'Khanewal District' (contencion).

**Casos de `base`, V3 frente a V0 (hasta 10).**

- Diálogo 2120, turno 3 (victoria): «What are the store names of the Hafizabad District?». district.District_name: 'Hafizabad' → 'Hafizabad District' (contencion).
- Diálogo 2120, turno 4 (victoria): «What about the store names of the Khanewal District?». district.District_name: 'Khanewal' → 'Khanewal District' (contencion).

**Casos de `base`, V4 frente a V0 (hasta 10).**

- Diálogo 2120, turno 3 (victoria): «What are the store names of the Hafizabad District?». district.District_name: 'Hafizabad' → 'Hafizabad District' (contencion).
- Diálogo 2120, turno 4 (victoria): «What about the store names of the Khanewal District?». district.District_name: 'Khanewal' → 'Khanewal District' (contencion).

## Límites

- Los turnos posteriores conservan el historial de la ejecución original.
- La contención ignora mayúsculas y todos los espacios; la similitud compara en minúsculas y sin espacios en los extremos.
- En `ag` y `g_ag` no hay intento sobre subesquema: las reglas R1 a R3 no cambian nada.
- La confianza de V1 a V4 se mide por su incremento sobre V0 en el SQL final; la de R1 a R3, por su incremento sobre R0 en el flujo.
