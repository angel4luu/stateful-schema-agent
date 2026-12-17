# Quickstart: validación de 006-restricciones

Desde `artefacto/`. `A-min-estado-col-r{k}` no se ejecuta con el modelo simulado por la CLI: sus candidatas por
*embeddings* llaman a la API ante una pregunta sin caché; las pruebas inyectan una fuente fija. Las órdenes con modelo real requieren la estimación previa y el límite de la autora (FR-014).

## 1. Pruebas sin gasto (US1)

```bash
uv run pytest tests/unit/inherit tests/integration/test_inherit_configs.py
uv run ruff check src tests && uv run mypy src
```

Esperado:
- pruebas en verde;
- la regresión de huellas de A-min y A-min-estado-col sin cambios (SC-002);
- con el modelo simulado, los turnos t ≥ 2 con SQL previo analizable tienen `details.inherit.applied` y una decisión
  por restricción, y ningún turno 1 tiene llamada de decisión (SC-001).

```bash
uv run arnes run --config A-min-r1 --sample resultados/muestras/s2_tuning_s2026_n3.json --model simulado --level n100 --budget-usd 1 --yes
```

## 2. Ajuste (US2), con gasto

```bash
uv run arnes estimate --config A-min-estado-col-r1 --sample resultados/muestras/s2_tuning_s2026_n225.json --model gemini-2.5-flash-lite --level n100
uv run arnes run --config A-min-estado-col-r1 --sample resultados/muestras/s2_tuning_s2026_n225.json --model gemini-2.5-flash-lite --level n100 --budget-usd <límite> --yes
# ídem r2 y r3; después A-min-r<k> con la variante elegida
uv run arnes inherit-report --pair 20261203-234615_A-min-estado-col_train_s2026 <run_r1> --pair … --out resultados/restricciones/ajuste --level n100
uv run arnes inherit-power --pair 20261203-234615_A-min-estado-col_train_s2026 <run_rk> --capacity 1018 --out resultados/restricciones/ajuste/potencia.json
```

Esperado: un informe con las medidas de FR-008 por variante (SC-003), la variante elegida y el n recomendado.

## 3. Registro previo y compuerta (US3), con gasto

> **No se ejecutó** (2026-12-09): el ajuste fue negativo y la autora cerró la iteración sin compuerta
> (`resultados/restricciones/ajuste/decision.md`). Las órdenes quedan como referencia.

```bash
uv run python resultados/exploracion/s4b/muestra.py <N>
uv run arnes check-gold --sample s4b_cosql_s2026_n<N>.json --data-root datos_externos/cosql_ampliado/n100
# commit de preregistro.md (aprobado por la autora) ANTES de la primera ejecución
uv run arnes run --config A-min --sample s4b_cosql_s2026_n<N>.json … --prereg specs/006-restricciones/preregistro.md
# ídem A-min-r<k>, A-min-estado-col, A-min-estado-col-r<k>
uv run arnes inherit-gate --prereg specs/006-restricciones/preregistro.md --ag … --e2 … --data-root … --out resultados/restricciones/compuerta
```

Esperado:
- el commit del registro previo precede a las cuatro ejecuciones (SC-004);
- el gasto de cada ejecución no supera su límite (SC-005);
- en `resultados/` solo hay agregados de CoSQL (SC-006).

## 4. Cierre (US4)

```bash
cd .. && make cifras-s4b && make tesis
```

Esperado: `latex/tesis/cifras_s4b.tex` regenerado y la tesis compilada sin referencias indefinidas (SC-007).
