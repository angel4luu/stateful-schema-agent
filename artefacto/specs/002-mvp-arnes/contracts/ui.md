# Contrato: interfaz web local (US4)

Se abre con `uv run arnes ui [--port 8000]`; escucha solo en `127.0.0.1` (FR-016). Las páginas son HTML generado en el
servidor, en español; flujo aprobado en 15b.2 y maquetas en `../ui/`. Los
fragmentos marcados «parcial» los pide HTMX. Ninguna respuesta contiene la clave del proveedor (FR-020).

## Pantallas

| Ruta | Pantalla | Contenido | Requisitos |
|---|---|---|---|
| `GET /?config={configuración}` | Ejecuciones | Pestañas «Todas» y una por configuración, con los códigos de la tesis (las no construidas, desactivadas; las variantes exploratorias, en un grupo plegado); tabla: estado, configuración, modelo, fecha, QM, IM, EX, coste; aviso si falta la clave; botón «Nueva ejecución» (desactivado sin clave o con una ejecución en curso) | FR-017, US4-1 |
| `GET /runs/{run_id}` | Detalle de ejecución | Etiqueta de la configuración; banda de cifras IM, QM, EX y coste; curva y tabla por grupo de turno (1, 2, 3, 4, > 4, con n); coste estimado y real; contadores de fallos; lista de diálogos con acierto por turno; si está en curso, bloque de avance; si está detenida, «Reanudar» | FR-017, FR-019, US4-2, US4-5 |
| `GET /runs/{run_id}/dialogues/{index}` | Diálogo | Una fila por turno: pregunta, consulta producida, consulta de referencia, resultado (≤ 100 filas) o error, QM ✓/✗, EX ✓/✗, *tokens* y coste | FR-017, US4-3 |
| `GET /compare` | Con y sin estado | Par de ejecuciones de `config/comparacion.toml`: tokens, coste, EX t ≥ 2 y veredicto del informe de la compuerta; tokens por turno; configuración. Sin los registros, 404 | Cierre del MVP |
| `GET /compare/dialogues/{index}` | Conversación | Ambas configuraciones turno a turno: tablas leídas, tokens, estado, respaldo, SQL, resultado, referencia (su SQL y su respuesta, ejecutada en la base local), EX y acumulado; se reproduce en el orden de ejecución (sin estado, con estado, comparación) con la latencia registrada, sin llamar al modelo (`#reproducir`: empieza vacía); se abre también desde el detalle de ambas ejecuciones | Cierre del MVP |
| `GET /new?config=…` | Nueva ejecución | Formulario: configuración (preseleccionada desde la pestaña activa), muestra, modelo; límite en USD | FR-018, US4-4 |
| `GET /_componentes` | Catálogo (solo desarrollo) | Cada componente con datos de ejemplo, para comparar con el sistema de diseño | FR-021 |

## Acciones y parciales

| Ruta | Tipo | Efecto | Requisitos |
|---|---|---|---|
| `POST /estimate` | parcial | Devuelve el coste estimado y la cota superior para la selección del formulario | FR-010, US4-4 |
| `POST /runs` | acción | Exige límite en USD y la casilla de confirmación; crea el bloqueo y lanza `arnes run … --yes` como proceso aparte; redirige al detalle | FR-018 |
| `POST /runs/{run_id}/resume` | acción | Igual que la anterior con `--run-id`; permite subir el límite | FR-013, FR-018 |
| `GET /runs/{run_id}/progress` | parcial (cada 2 s) | Turnos completados / total, coste acumulado / límite, estado; deja de consultar al terminar | FR-019 |

**Errores:** ejecución en curso → 409 con enlace a ella; límite ausente o sin confirmar → el formulario muestra el error
sin lanzar; `run_id` o diálogo inexistente → 404.
