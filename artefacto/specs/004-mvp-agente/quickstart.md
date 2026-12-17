# Quickstart: MVP-agente (004)

Guía de validación. Todas las órdenes desde `artefacto/`. Contratos en [contracts/](contracts/); entidades en
[data-model.md](data-model.md).

## 1. Calidad y pruebas (sin modelo, sin gasto)

```bash
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
```

Esperado: todo limpio; las pruebas de `agentic/` cubren cada rama de `choose_final` y la reanudación con corrección.

## 2. Configuraciones registradas

```bash
uv run python -c "from schema_agent.configs.base import available; print(available())"
```

Esperado: `A-min` y `A-min-estado` en la lista (y en las pestañas de `arnes ui`, sprint S3).

## 3. Muestra de estimación

```bash
uv run arnes sample --group tuning --n 225 --seed 2026
```

Esperado: `resultados/muestras/s2_tuning_s2026_n225.json`, con el grupo de ajuste completo.

## 4. Pruebas de humo y congelación de la instrucción (autora)

Hasta 5 diálogos fuera del grupo de ajuste, con límite en USD de la autora; después, commit propio de
`agentic/prompts/correccion.txt` antes de la estimación (FR-005).

## 5. Estimación de coste y ejecuciones (autora fija el límite)

```bash
M=resultados/muestras/s2_tuning_s2026_n225.json
uv run arnes estimate --config A-min --sample $M --model gemini-2.5-flash-lite
uv run arnes estimate --config A-min-estado --sample $M --model gemini-2.5-flash-lite
# A0 y C-min sobre la misma muestra (las ejecuciones de ajuste de S2 cubren solo 60 diálogos)
uv run arnes run --config <cfg> --sample $M --model gemini-2.5-flash-lite --budget-usd <límite de la autora>
```

## 6. Informe 2 × 2 y regla de rescate (sin modelo)

```bash
uv run arnes factorial --runs <A0> <C-min> <A-min> <A-min-estado>
```

Esperado: `resultados/factorial/<id>/informe.md` con los tres efectos, la interacción, las correcciones y la decisión
de rescate (activar o no). Si se activa: registro previo, ejecuciones en el grupo de rescate y `arnes rescue-gate`
(no implementada: el rescate no se activó y T034–T041 se omitieron).

## Resultado de la validación (T045, 2026-12-02; sin gasto)

| Paso | Resultado |
|------|-----------|
| 1    | `ruff check` y `ruff format --check` limpios; `mypy` sin errores (29 archivos); `pytest` 472 superadas (37 e2e excluidas) |
| 2    | `available()` incluye `A-min` y `A-min-estado` junto a A0, B1-min, B2-min, C-min y P |
| 3    | Muestra «idéntica»: 225 diálogos, 16 bases, 780 turnos (con o sin `--split train`) |
| 4    | Hecho en T029–T030 (`81a88ac`, `9b66a05`); no se repite |
| 5    | `arnes estimate` de A-min: 0,056326 USD (cota 0,766842; con una corrección por turno 0,157658); solo cuenta *tokens* |
| 6    | `arnes factorial --out` sobre las cuatro ejecuciones reproduce `informe.json` idéntico; rescate: no activar |

Sin cambios de órdenes ni rutas, salvo la nota sobre `arnes rescue-gate`.
