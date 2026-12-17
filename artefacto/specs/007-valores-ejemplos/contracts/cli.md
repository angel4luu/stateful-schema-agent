# Contrato: órdenes del arnés (007)

`run`, `estimate`, `metrics` y `check-gold` no cambian; aceptan las doce configuraciones nuevas por su nombre.

## `arnes fewshot-bank`

```text
uv run arnes fewshot-bank --sample resultados/muestras/s2_tuning_s2026_n225.json [--sample …] --budget-usd <límite> [--yes]
```

- Construye el banco (R1) y calcula, por lotes y con caché, los vectores del banco (textos de V1–V3) y de las preguntas
  de las muestras dadas (R2).
- Imprime el número de diálogos, turnos y bases del banco, su huella y la cota de gasto antes de llamar; sin `--yes`,
  pide confirmación. Se detiene al alcanzar el límite.
- Con todos los vectores en caché, no llama a la API (las ejecuciones con modelo simulado tampoco).

## `arnes fewshot-report`

```text
uv run arnes fewshot-report --pair <run_sin> <run_con> [--pair …] --out resultados/ejemplos/ajuste [--level n100 | --data-root RAÍZ]
```

- Cada `--pair` empareja una ejecución sin componente y otra con componente:
  - misma muestra, modelo y raíz (huella de `tables.json`; comprobado);
  - `<run_con>` es una configuración `-ej{k}[v]` del mismo brazo, o `<run_sin>` es `-ej{k}` y `<run_con>` es
    `-ej{k}v` (medida de la búsqueda de valores).
- Escribe `informe.{json,md}` con las medidas del modelo de datos, la variante elegida (regla de FR-008) y la decisión
  sobre la búsqueda de valores (Q1). No llama al modelo; repetirla da el mismo informe (FR-019).

## `arnes fewshot-power`

```text
uv run arnes fewshot-power --pair <run_sin_E2> <run_con_E2> --capacity 1018 --out resultados/ejemplos/ajuste/potencia.json
```

- Tabla de n frente a la diferencia mínima detectable y n recomendado (R10). No llama al modelo.

## `arnes fewshot-gate`

```text
uv run arnes fewshot-gate --prereg specs/007-valores-ejemplos/preregistro.md \
  --ag <A-min> <A-min-ejk[v]> --e2 <A-min-estado-col> <A-min-estado-col-ejk[v]> \
  --data-root datos_externos/cosql_ampliado/n100 --out resultados/ejemplos/compuerta
```

- Rechaza las ejecuciones sin la referencia del registro previo, con otra muestra, modelo o raíz, o con otra
  configuración que la registrada.
- Escribe `informe.{json,md}` con los criterios de FR-017, su resultado y el veredicto, y la ΔEX de Ag sin criterio.

## *Script* de muestra (fuera de la CLI, como R21)

```text
uv run python resultados/exploracion/s4c/muestra.py <N>
```

- Escribe `resultados/muestras/s4c_cosql_s2026_n<N>.json` (diálogos del orden de R21 tras los 900 primeros).
- Termina con error si N supera la capacidad o si hay intersección con `r21_cosql_s2026_n900.json`.
