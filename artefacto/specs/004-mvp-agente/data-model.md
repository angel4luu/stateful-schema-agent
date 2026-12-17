# Data Model: MVP-agente (004)

Entidades nuevas; las de 002 y 003 (`TurnInput`, `ConfigOutput`, `TurnRecord`, `SchemaState`, `Ratio`, `Interval`) se
reutilizan sin cambios. Todas las nuevas son `dataclass(frozen=True, slots=True)` y se serializan con `to_dict()`.

## CorrectionTrigger (StrEnum)

`error` | `timeout` | `empty`. Se deriva de la `Execution` del primer intento: `ok = False` y `timed_out` → `timeout`;
`ok = False` (incluido SQL vacío) → `error`; `ok = True` y sin filas → `empty`; en otro caso, sin disparo.

## FinalReason (StrEnum)

`first_ok` (sin corrección) | `corrected` | `no_change` | `kept_first_corrected_failed` |
`kept_first_corrected_unparsable` | `kept_first_corrected_empty` | `kept_first_correction_overflow` (la
corrección supera la ventana de contexto; se conserva el primer SQL).

## Attempt

| Campo        | Tipo                 | Regla                                                        |
|--------------|----------------------|--------------------------------------------------------------|
| `sql`        | `str`                | Puede ser vacío                                              |
| `execution`  | `Execution`          | De `harness/sql_exec.execute` (solo lectura, 30 s)            |
| `parse_ok`   | `bool`               | `SqlElementExtractor` de 003 (R4)                            |

## CorrectionStep

| Campo        | Tipo                  | Regla                                                       |
|--------------|-----------------------|-------------------------------------------------------------|
| `trigger`    | `CorrectionTrigger`   | Motivo del disparo                                          |
| `message`    | `str`                 | Mensaje de error, de tiempo agotado o aviso de vacío        |
| `attempt`    | `Attempt`             | El SQL corregido y su ejecución                             |

## AgenticTurn (`details["agentic"]` del registro de turno)

| Campo         | Tipo                      | Regla                                                       |
|---------------|---------------------------|-------------------------------------------------------------|
| `first`       | `Attempt`                 | Siempre                                                     |
| `correction`  | `CorrectionStep \| None`  | Como máximo una (FR-002)                                    |
| `final_sql`   | `str`                     | `choose_final(first, correction)` (FR-004)                  |
| `reason`      | `FinalReason`             | Motivo de la elección                                       |

Validaciones: `correction is None` ⇔ `reason == first_ok`; `final_sql` es `first.sql` o `correction.attempt.sql`.
Los detalles de la configuración envuelta (estado, traza, subesquema de C-min) se conservan en `details` tal como los
produce 003; el estado registrado corresponde al inicio del turno, y el del turno siguiente se reconstruye desde los
`final_sql` (FR-007, FR-008).

## FactorialEstimate (informe de US2)

| Campo            | Contenido                                                                             |
|------------------|---------------------------------------------------------------------------------------|
| `runs`           | Identificadores de A0, C-min, A-min y A-min-estado; exige la misma muestra y modelo   |
| `metrics`        | Por configuración: EX t ≥ 2, IM, QM, EX por grupo de turno, coste medio por turno     |
| `effects`        | `agent`, `state_in_agent`, `state_single_call` (referencia) (`Interval`) e `interaction` |
| `corrections`    | Por configuración agéntica: tasa, cambios, incorrecto→correcto, correcto→incorrecto, motivos |
| `after_previous` | EX tras turno anterior correcto y tras turno anterior erróneo, por configuración     |
| `g1b`            | Recuerdo de tablas del subesquema de A-min-estado                                     |
| `provenance`     | Comprobación de FR-008 en A-min-estado                                                |
| `rescue`         | `RescueDecision`: `activate: bool`, efecto, límite inferior, umbrales                 |

## RescueGateReport (US3, condicional)

Como `GateReport` de 003 con los criterios G1(b), G2′, G3′, G4′ y procedencia de FR-015, más la hipótesis secundaria
del flujo agéntico y la interacción sin veredicto; incluye la referencia al registro previo y la huella de los
parámetros del estado.
