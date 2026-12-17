# Quickstart: validar el MVP de extremo a extremo

## Requisitos previos

- `uv` instalado; SParC extraído en `datos_externos/sparc/extraido/sparc/` (ver `README.md` de la raíz).
- `GEMINI_API_KEY=...` en `.env`, en la raíz del repositorio (ignorado por git).
- Desde `artefacto/`: `uv sync` y `uv run playwright install chromium` (navegador de las pruebas de la interfaz).

## Escenarios

| # | Orden | Resultado esperado | Criterio |
|---|---|---|---|
| 1 | `uv run pytest` | Todas las pruebas pasan sin llamar al proveedor (modelo simulado) | FR-002, FR-013 |
| 2 | `uv run arnes sample --split train --n 20 --seed 2026` (dos veces) | 20 diálogos de 20 bases distintas; la segunda vez, selección idéntica | SC-005 |
| 3 | `uv run arnes check-gold --sample resultados/muestras/train_s2026_n20.json` | QM, IM y EX = 100 % | SC-004 |
| 4 | `uv run arnes models` | Lista de modelos; se fija uno según research.md (R3) y su precio en `config/precios.toml` | FR-014 |
| 5 | `uv run arnes estimate --config P --sample … --model <m>` | Coste estimado y cota superior en USD | FR-010 |
| 6 | `uv run arnes run --config P --sample … --model <m> --budget-usd <límite>` | Ejecución completa sin intervención; `resultados/<run_id>/resumen.json` con QM, IM, EX, grupos de turno y coste ≤ límite | SC-002, SC-003, SC-006, SC-007 |
| 7 | Interrumpir el escenario 6 (Ctrl+C) y repetir con `--run-id <id>` | Continúa en el primer turno sin registro; ninguna llamada repetida | FR-013 |
| 8 | Repetir el escenario 6 con un límite menor que la estimación | Se detiene con `stopped_budget` y es reanudable | aclaración 3 |
| 9 | `uv run arnes metrics --run-id <id>` | Valores idénticos a los del resumen | SC-005 |
| 10 | Revisar `runs/<id>/turns.jsonl` | Cada turno t > 1 tiene en `input.previous_predicted_sql` las consultas producidas, nunca las de referencia | SC-001 |
| 11 | `uv run arnes ui` y abrir `http://127.0.0.1:8000` | Lista → ejecución → diálogo con las mismas cifras que el resumen | US4, SC-008 |
| 12 | Lanzar desde la interfaz con un límite menor que la estimación | Avance visible; se detiene por el límite; «Reanudar» continúa sin repetir llamadas | SC-009 |
| 13 | `uv run pytest tests/e2e` | Recorridos de Playwright y capturas sin diferencias frente a las imágenes de referencia aprobadas por la autora | FR-021 |
