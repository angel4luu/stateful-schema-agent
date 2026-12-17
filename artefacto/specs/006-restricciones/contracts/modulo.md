# Contrato: módulo de restricciones heredadas y configuraciones

## Enumeración

```python
ConstraintEnumerator(extractor: SqlElementExtractor).enumerate(ti: TurnInput) -> Enumeration
```

- `ti.turn == 1` → `first_turn`. SQL previo vacío → `empty`. El extractor no da `OK` → `unparseable`. Sin
  restricciones → `no_constraints`.
- No llama al modelo ni lanza excepciones. Es determinista: la misma entrada da la misma enumeración.

## Decisión

```python
DecisionStep(client: LLMClient, template: str).decide(ti: TurnInput, en: Enumeration) -> tuple[Decision, LLMCall]
DecisionParser.parse(text: str, en: Enumeration) -> Decision
```

- Solo se llama con `en.status == ok`. El *prompt* no contiene el esquema (R5).
- `parse` no lanza excepciones; una respuesta inválida da `Decision(valid=False, reason=…)`.

## Envoltorio

```python
InheritWrapper(inner: SingleCallConfig, client: LLMClient, variant: InheritVariant, enumerator_for: Callable[[str], ConstraintEnumerator])
```

- Cumple `SingleCallConfig` (`start_dialogue`, `build_prompt`, `answer`, `prompt_sha256`, `params_sha256`).
- `build_prompt(ti)` = *prompt* de `inner` + sección de la variante, insertada antes de `Current question:` (anclaje
  único; si no lo es, `ValueError`). Sin módulo aplicado, devuelve el *prompt* de `inner` sin cambios.
- `answer(ti)`:
  - una llamada de generación;
  - en V1 y V3, una llamada de decisión como máximo por entrada distinta (caché, R6);
  - `ConfigOutput.llm_calls` incluye la decisión la primera vez, y `details` = detalles de `inner` + `inherit`.
- Una decisión inválida (V1, V3) → el turno se genera con el *prompt* de `inner` y `skip_reason = invalid_decision`.

## Configuraciones registradas

| Nombre | Construcción | Brazo |
|---|---|---|
| `A-min-r1`, `A-min-r2`, `A-min-r3` | `AgenticConfig(InheritWrapper(ConfigA0, Vk))` con el ejecutor y el extractor de A-min | Ag + módulo |
| `A-min-estado-col-r1`, `-r2`, `-r3` | `AMinStateKeepColumns(inner=InheritWrapper(_CMinWith, Vk), full=A-min-r{k})` con caché compartida | Ag+E2 + módulo |

Atributos:
- `sprint = "S4b"`, `version = "1"`;
- `description` nombra la variante;
- `prompt_sha256` según R3;
- `params_sha256` el de la configuración envuelta.

`_reserve` de cada una = la reserva de la configuración envuelta más `max_call_cost_usd` de la llamada de decisión (V1,
V3).

La subclase llama al constructor congelado con `full=` (parámetro de inyección que ya existe), envuelve después
`self.inner` y recalcula `prompt_sha256` (R3); no cambia el código de 005. La fuente de candidatas, los parámetros y
el ejecutor son los mismos que en la configuración congelada.
