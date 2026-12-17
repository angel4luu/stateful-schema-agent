# Contrato: interfaz común de las configuraciones (FR-002)

Toda configuración (P en este sprint; R, A, B1, B2 y C después) implementa la misma interfaz, y el arnés no conoce
otra cosa de ella:

```text
Configuration
  name: str                      # "P", "R", "A", ...
  version: str                   # cambia si cambia su lógica o su prompt
  start_dialogue(db_id) -> None  # reinicia su estado interno (el estado del esquema en B2 y C)
  answer(turn_input: TurnInput) -> ConfigOutput
```

- `TurnInput` y `ConfigOutput` se definen en [data-model.md](../data-model.md).
- La configuración no recibe nunca el SQL de referencia; el arnés no le entrega más que `TurnInput` (FR-005).
- Toda llamada al modelo pasa por el cliente común (`llm/`), que aplica la decodificación fijada, cuenta *tokens* y
  coste, aplica los reintentos y comprueba el límite de coste; una configuración no llama al proveedor por su cuenta.
- **P:** `start_dialogue` no guarda nada; `answer` usa `previous_questions`, `question` y `schema_ddl`, ignora
  `previous_predicted_sql`, y hace una sola llamada.
- Una configuración se registra por nombre en `configs/` y se elige con `--config`.
