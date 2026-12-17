# Contrato: órdenes nuevas o ampliadas de `arnes`

Las órdenes de S1 ([002/contracts/cli.md](../../002-mvp-arnes/contracts/cli.md)) no cambian salvo lo indicado.

| Subcomando | Argumentos | Efecto | Requisitos |
|---|---|---|---|
| `groups` | `--seed 2026` | Escribe `resultados/muestras/s2_grupos_s2026.json`; si existe, comprueba que es idéntico | FR-010 |
| `sample` (ampliado) | `--group {tuning,confirmation,rescue} --n <n> --seed 2026` | Muestra por rondas dentro del grupo (R6), con `group` y `criteria` | FR-010 |
| `estimate`, `run` (ampliados) | `--config {P,A0,B1-min,B2-min,C-min}` | Como en S1; `run.json` guarda `params_sha256` | FR-011, R9 |
| `run` (ampliado) | `--prereg <ruta>` | Exige el archivo versionado y sin cambios; guarda huella y commit | FR-014, R11 |
| `parser-check` | `--split train` | Analiza todas las referencias con `SqlElementExtractor`; escribe el porcentaje y los fallos en `resultados/compuerta/analizador_train.json` | FR-007, SC-002 |
| `power` | `--a0 <run_id> --cmin <run_id> --capacity <grupos>` | SE_aj, n para el 80 % de potencia (≥ 200, ≤ capacidad) y diferencia mínima detectable | FR-014, R7 |
| `gate` | `--runs <A0> <B1-min> <B2-min> <C-min> [--robustness <4 run_ids>] [--g1-only --sample <ruta>]` | Calcula G1–G4 y secundarios sin llamar al modelo; escribe `resultados/compuerta/<id>/informe.json` y un resumen en texto; con `--g1-only`, G1(a) sobre una muestra sin ejecuciones | FR-017, SC-006–SC-011 |
| `tuning-criterion` | `--runs <…>` | Criterio de la iteración: EX t ≥ 2 de B2-min o de C-min con G1(b) | FR-013 |

**Errores:** ejecuciones de `gate` con muestras, modelo o registro previo distintos → error y salida ≠ 0;
`--prereg` con cambios sin versionar → error, sin llamadas; `--config` desconocida → error con el catálogo.
