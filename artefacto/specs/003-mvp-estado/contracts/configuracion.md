# Contrato: configuraciones de S2 sobre la interfaz común

Interfaz de S1 sin cambios ([002/contracts/configuracion.md](../../002-mvp-arnes/contracts/configuracion.md)):
`name`, `version`, `start_dialogue(db_id)`, `answer(turn_input) -> ConfigOutput`; toda llamada pasa por el cliente común.
Novedades: atributos de catálogo (`label`, `description`, `sprint`), `uses_predicted_sql = True` (la estimación usa el
SQL de referencia como aproximación, declarado) y `ConfigOutput.details` ([data-model.md](../data-model.md)).

| Nombre (clase) | Plantilla | Usa de `TurnInput` | Vista de elementos | Vista del esquema | `details` |
|---|---|---|---|---|---|
| `A0` (`A0`) | `a0.txt` (P v2 literal + SQL_t−1) | preguntas, SQL_t−1, esquema | — | `FullSchemaView` | — |
| `B1-min` (`B1Min`) | `estado.txt` | + SQL_t−1 analizado | `CarryOverView`, sin memoria | `ActiveFirstSchemaView` (tablas de SQL_t−1) | bloque, `prev_parse_status` |
| `B2-min` (`B2Min`) | `estado.txt` | + historial predicho completo | `MemoryView`, con origen y edad | `ActiveFirstSchemaView` (tablas del estado) | + estado, traza |
| `C-min` (`CMin`) | `estado.txt` | igual que B2-min + pregunta | `MemoryView` | `RestrictedSchemaView(LexicalCandidates)` (completo en t = 1) | + `restricted` |

`B1Min`, `B2Min` y `CMin` heredan de `StatefulConfig` (método plantilla de `answer()`) y solo declaran sus dos
estrategias (R14; [estado.md](estado.md)).

- **Una llamada por turno** en las cuatro; sin herramientas, ejemplos ni reintento.
- **Estado interno:** ninguno. `start_dialogue` solo carga el `DbSchema`; el estado se recalcula en cada `answer` desde
  `previous_predicted_sql` (R3), de modo que reanudar a mitad de diálogo da el mismo estado (FR-021).
- **Versión:** `name` + versión de plantilla; la huella de `config/estado.toml` va en `run.json` (R9).
- **D1:** B1-min y B2-min usan la misma plantilla, la misma función de representación y la misma ordenación del esquema;
  solo cambian `with_memory` y la vista de elementos (`CarryOverView` frente a `MemoryView`).
