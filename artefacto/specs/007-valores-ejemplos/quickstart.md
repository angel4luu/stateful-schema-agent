# Quickstart: validación de 007-valores-ejemplos

Desde `artefacto/`. Las ejecuciones con modelo simulado necesitan los vectores en caché (paso 2) o un *embedder* fijo
(las pruebas lo inyectan). Las órdenes con modelo real requieren la estimación previa y el límite de la autora (FR-018).

## 1. Pruebas sin gasto (US1)

```bash
uv run pytest tests/unit/test_fewshot_*.py tests/unit/test_cli_fewshot.py tests/integration/test_fewshot_configs.py
uv run ruff check src tests && uv run mypy
```

Esperado: pruebas en verde; la regresión de huellas de A-min y A-min-estado-col sin cambios (SC-002); en cada turno,
ejemplos de otras bases y fuera de la muestra de ajuste, con turno anterior en t ≥ 2 (SC-001).

## 2. Vectores del banco (US1/US2), con gasto mínimo

```bash
uv run arnes fewshot-bank --sample resultados/muestras/s2_tuning_s2026_n225.json --budget-usd <límite>
uv run arnes run --config A-min-ej1v --sample resultados/muestras/s2_tuning_s2026_n3.json --model simulado --level n100 --budget-usd 1 --yes
```

Esperado: cota de gasto < 0,1 USD; la ejecución simulada registra `details.fewshot` sin llamar a la API.

## 3. Ajuste (US2), con gasto

```bash
uv run arnes estimate --config A-min-estado-col-ej1 --sample resultados/muestras/s2_tuning_s2026_n225.json --model gemini-2.5-flash-lite --level n100
uv run arnes run --config A-min-estado-col-ej1 --sample resultados/muestras/s2_tuning_s2026_n225.json --model gemini-2.5-flash-lite --level n100 --budget-usd <límite> --yes
# ídem ej2 y ej3; después, según R9, A-min-estado-col-ej<k>v y A-min-ej<k>[v]
uv run arnes fewshot-report --pair 20261203-234615_A-min-estado-col_train_s2026 <run_ej1> --pair … --out resultados/ejemplos/ajuste --level n100
uv run arnes fewshot-power --pair 20261203-234615_A-min-estado-col_train_s2026 <run_ejk> --capacity 1018 --out resultados/ejemplos/ajuste/potencia.json
```

Esperado: informe con las medidas de FR-011 por variante (SC-003), la variante elegida, la decisión sobre la búsqueda
de valores y el n recomendado; si ninguna variante mejora Ag+E2, `decision.md` con la decisión de la autora.

## 4. Registro previo y compuerta (US3), con gasto, solo si el ajuste lo justifica

> **No se ejecutó** (2026-12-09): el ajuste fue negativo y la autora cerró la iteración sin compuerta
> (`resultados/ejemplos/ajuste/decision.md`). `muestra.py` y `fewshot-gate` no se implementaron; las órdenes quedan
> como referencia.

```bash
uv run python resultados/exploracion/s4c/muestra.py <N>
uv run arnes fewshot-bank --sample resultados/muestras/s4c_cosql_s2026_n<N>.json --data-root datos_externos/cosql_ampliado/n100 --budget-usd <límite>
# commit de preregistro.md (aprobado por la autora) ANTES de la primera ejecución
uv run arnes run --config A-min --sample s4c_cosql_s2026_n<N>.json … --prereg specs/007-valores-ejemplos/preregistro.md
# ídem A-min-ej<k>[v], A-min-estado-col, A-min-estado-col-ej<k>[v]
uv run arnes fewshot-gate --prereg specs/007-valores-ejemplos/preregistro.md --ag … --e2 … --data-root … --out resultados/ejemplos/compuerta
```

Esperado: el commit del registro previo precede a las cuatro ejecuciones (SC-004); el gasto de cada una no supera su
límite (SC-005); en `resultados/` solo hay agregados de CoSQL (SC-006).

## 5. Análisis de cierre del producto mínimo (sin gasto)

```bash
for a in mapa politicas valores s5 arreglos; do uv run python resultados/exploracion/cierre_mvp/claude/$a.py; done
.venv/bin/python resultados/exploracion/cierre_mvp/codex/d.py --verify   # réplica de Codex (ídem mapa, politicas, valores, arreglos)
```

Esperado: `*.json` y `*.md` idénticos a los versionados; necesita las raíces `datos_externos/sparc_ampliado/n100` y
`datos_externos/cosql_ampliado/n100` y las ejecuciones de `runs/` citadas en cada script.

## 6. Cierre (US4)

```bash
cd .. && make cifras-s4c && make tesis
```

Esperado: `latex/tesis/cifras_s4c.tex` regenerado y la tesis compilada sin referencias indefinidas (SC-007).
