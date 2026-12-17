# Contrato: órdenes nuevas o ampliadas de `arnes`

Las órdenes de S1 y S2 ([003/contracts/cli.md](../../003-mvp-estado/contracts/cli.md)) no cambian salvo lo indicado.

| Subcomando                    | Argumentos                                                         | Efecto                                                                                                   | Requisitos      |
|-------------------------------|--------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------|-----------------|
| `sample` (sin cambios)        | `--group tuning --n 225 --seed 2026`                               | Muestra de estimación = grupo de ajuste completo (R6)                                                    | FR-011          |
| `estimate`, `run` (ampliados) | `--config {A-min,A-min-estado}`                                    | Como en S2; `estimate` informa coste sin correcciones, con una corrección por turno (cota) y cota superior | FR-010, SC-005 |
| `run` (sin cambios)           | `--prereg <ruta>`                                                  | Solo para el rescate: exige `specs/004-mvp-agente/preregistro.md` versionado y sin cambios               | FR-014          |
| `factorial`                   | `--runs <A0> <C-min> <A-min> <A-min-estado>`                       | Informe 2 × 2 sin modelo en `resultados/factorial/<id>/informe.{json,md}`, con la regla de rescate       | FR-012, FR-013  |
| `rescue-gate`                 | `--runs <A0> <C-min> <A-min> <A-min-estado> --prereg <ruta>`       | Compuerta G′ sin modelo en `resultados/compuerta/<id>/`                                                  | FR-015, FR-016  |

**Errores:** ejecuciones con muestras, modelo o (en `rescue-gate`) registro previo distintos → error y salida ≠ 0;
configuraciones en orden distinto del esperado (comprobado por `run.json`) → error; `rescue-gate` sobre una muestra
que no sea del grupo de rescate → error.
