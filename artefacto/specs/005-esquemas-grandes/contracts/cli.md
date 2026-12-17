# Contrato: órdenes nuevas o ampliadas de `arnes`

Las órdenes de S1–S3 ([004/contracts/cli.md](../../004-mvp-agente/contracts/cli.md)) no cambian salvo lo indicado.

| Subcomando                                  | Argumentos                                                         | Efecto                                                                                                  | Requisitos         |
|---------------------------------------------|--------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|--------------------|
| `enlarge`                                   | `--level {n20,n50,n100} [--check-only]`                            | Construye la raíz del nivel para las bases de los grupos de ajuste y confirmación y escribe `resultados/ampliacion/<nivel>/{manifiesto,comprobacion}.json`     | FR-001–FR-003      |
| `run`, `estimate`, `metrics`, `check-gold` (ampliados) | `--level <nivel>` o `--data-root <ruta>`                 | Usan la raíz indicada; `run.json` guarda nivel y huella; `estimate` da el tamaño del esquema por turno  | FR-004–FR-007, FR-017 |
| `sample` (ampliado)                         | `--group confirmation --exclude <muestra> --n <n> --seed 2026`     | Muestra de confirmación sin los diálogos de la muestra excluida                                         | FR-013             |
| `power` (ampliado)                          | `--metric token-ratio-ex --runs <A-min> <A-min-estado> --delta 2 --min-reduction 0.30` | Potencia de la compuerta con la variabilidad del ajuste en n100                           | FR-012             |
| `scale-report`                              | `--level <nivel> --runs <A0> <C-min> <A-min> <A-min-estado>`       | Informe sin modelo en `resultados/escala/<id>/informe.{json,md}`, con FR-010                            | FR-008–FR-010      |
| `efficiency-gate`                           | `--runs <A-min> <A-min-estado> --prereg <ruta>`                    | Compuerta sin modelo en `resultados/compuerta/s4_<id>/`                                                 | FR-012–FR-014      |
| `ehrseqsql-import`                          | `--src <ruta> --out <raíz> --n 150 --seed 2026 [--retrieved-at]`   | Adapta EHR-SeqSQL al formato de SParC (`train.json`); escribe muestra y procedencia                     | FR-015, FR-016     |

**Errores:** ejecuciones de niveles, muestras, modelo o raíces distintos en un mismo informe → error y salida ≠ 0;
`run --prereg` o `efficiency-gate` con un registro previo no versionado o modificado → error; `sample` que incluya
diálogos del grupo de rescate o de *dev* → error; `enlarge` sobre una raíz existente con otra huella → error.
