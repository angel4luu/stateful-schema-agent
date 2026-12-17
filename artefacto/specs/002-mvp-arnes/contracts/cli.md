# Contrato: orden `arnes`

Se ejecuta desde `artefacto/` con `uv run arnes <subcomando>`. Toda salida legible va a la terminal; los archivos, a
`runs/` (no versionado) y `resultados/` (versionado). Código de salida 0 si termina bien; distinto de 0 si falla o se
detiene.

| Subcomando | Argumentos | Efecto | Requisitos |
|---|---|---|---|
| `sample` | `--split train --n 20 --seed 2026` | Escribe `resultados/muestras/train_s2026_n20.json`; si ya existe, comprueba que la nueva selección es idéntica | FR-004, SC-005 |
| `estimate` | `--config P --sample <ruta> --model <nombre>` | Muestra el coste estimado y su cota superior; no llama al modelo salvo para contar *tokens* | FR-010 |
| `run` | `--config P --sample <ruta> --model <nombre> --budget-usd <USD> [--yes] [--run-id <id>]` | Estima, pide confirmación (salvo `--yes`), ejecuta y escribe el resumen; con `--run-id` de una ejecución no terminada, la reanuda | FR-001, FR-005, FR-006, FR-010–FR-013, SC-006, SC-007 |
| `metrics` | `--run-id <id>` | Recalcula las métricas desde `turns.jsonl` sin llamar al modelo y compara con el resumen registrado | FR-009, SC-005 |
| `check-gold` | `--sample <ruta>` | Evalúa las consultas de referencia como predicciones; debe dar 100 % en QM, IM y EX | FR-009, SC-004 |
| `models` | — | Lista los modelos disponibles para la clave (para fijar el modelo, R3) | FR-014 |
| `ui` | `[--port 8000]` | Abre la interfaz local en `127.0.0.1` ([ui.md](ui.md)) | FR-016–FR-021 |

**Errores comunes:** falta `GEMINI_API_KEY` → mensaje y salida ≠ 0, sin llamadas; huella de la muestra o de
`train.json` distinta → la carga falla; `--budget-usd` ausente en `run` → error de argumentos; el límite se alcanza →
estado `stopped_budget`, mensaje con el coste gastado y la orden para reanudar.
