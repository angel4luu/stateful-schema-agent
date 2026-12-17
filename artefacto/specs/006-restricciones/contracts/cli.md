# Contrato: órdenes del arnés (006)

`run`, `estimate`, `metrics` y `check-gold` no cambian; aceptan las seis configuraciones nuevas por su nombre.

## `arnes inherit-report`

```text
uv run arnes inherit-report --pair <run_sin> <run_con> [--pair …] --out resultados/restricciones/ajuste [--level n100 | --data-root RAÍZ]
```

- Cada `--pair` empareja una ejecución sin módulo y otra con módulo:
  - misma muestra, modelo y raíz (comprobado);
  - `<run_con>` debe ser una configuración `-r{k}` del mismo brazo.
- Escribe `informe.{json,md}` con las medidas del modelo de datos y la variante elegida (regla de FR-006, sobre los
  pares de Ag+E2).
- No llama al modelo; repetirla con los mismos registros da el mismo informe (FR-015).

## `arnes inherit-power`

```text
uv run arnes inherit-power --pair <run_sin_E2> <run_con_E2> --capacity 1018 --out resultados/restricciones/ajuste/potencia.json
```

- Escribe la tabla de n frente a la diferencia mínima detectable y el n recomendado (R8). No llama al modelo.

## `arnes inherit-gate`

```text
uv run arnes inherit-gate --prereg specs/006-restricciones/preregistro.md \
  --ag <A-min> <A-min-rk> --e2 <A-min-estado-col> <A-min-estado-col-rk> \
  --data-root datos_externos/cosql_ampliado/n100 --out resultados/restricciones/compuerta
```

- Rechaza las ejecuciones:
  - sin la referencia del registro previo (`run.json → prereg.sha256`);
  - con otra muestra, otro modelo u otra raíz;
  - o con otra variante que la registrada.
- Escribe `informe.{json,md}` con los criterios de FR-013, su resultado y el veredicto, y la ΔEX de Ag sin criterio.
  No llama al modelo.

## *Script* de muestra (fuera de la CLI, como R21)

```text
uv run python resultados/exploracion/s4b/muestra.py <N>
```

- Escribe `resultados/muestras/s4b_cosql_s2026_n<N>.json` (diálogos del orden de R21 tras los 900 primeros).
- Imprime bases, turnos y turnos t ≥ 2.
- Termina con error si N supera la capacidad o si hay intersección con `r21_cosql_s2026_n900.json`.
