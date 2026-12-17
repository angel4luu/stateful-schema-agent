# Research: MVP — arnés de evaluación multiturno con la configuración P

Fase 0 del plan. Cada decisión es de tipo «Ingeniería» (principio II) salvo que se indique otro.

## R1. Código oficial de evaluación

- **Decisión:** usar `test-suite-sql-eval` de los autores de Spider y SParC (github.com/taoyds/test-suite-sql-eval,
  *commit* `e97acc546ecbee8fa27fa8dbf025ef61493a876c`, 2022-08-03), copiado en `artefacto/vendor/test_suite_sql_eval/`
  con su `LICENSE` y un `PROCEDENCIA.md` (URL, *commit*, fecha de copia, archivos). Se invoca con `--etype all`, sin
  `--plug_value` (P predice los valores) y sin `--keep_distinct` (comparación justa con la coincidencia exacta
  clásica, según su README).
- **Razón:** su README lo declara métrica oficial de Spider, SParC y CoSQL desde octubre de 2020; calcula la
  coincidencia exacta por conjuntos (QM), la ejecución (EX), los grupos de turno 1, 2, 3, 4 y > 4 y la coincidencia de
  todo el diálogo (`joint_all`, es decir, IM). Licencia Apache-2.0, que permite copiarlo con su aviso. Funciona en
  Python 3.
- **Alternativas descartadas:** `taoyds/sparc/evaluation.py` (probado en Python 2.7, sin licencia en el repositorio y
  sustituido como métrica oficial; además ignoraba el último diálogo, según un comentario del código nuevo);
  reimplementar las métricas (rompe la comparabilidad, FR-007).
- **Uso por turno:** `evaluate()` solo imprime agregados. El adaptador (`metrics/`) recorre los diálogos con las mismas
  funciones del código oficial (`get_sql`, `Evaluator.eval_exact_match` tras `rebuild_sql_val` y `rebuild_sql_col`,
  `eval_exec_match`) para obtener QM y EX de cada turno, y una prueba de integración comprueba que sus agregados
  coinciden con la salida de la orden oficial sobre los mismos archivos.
- **Particularidades declaradas, que se conservan para no alterar la métrica:** una predicción que no se puede
  analizar se compara como SQL vacío (cuenta como no coincidente; el adaptador cuenta estos casos, caso límite de la
  especificación); la cadena `value` de la predicción se sustituye por `1` antes de evaluar; el tiempo de espera de la
  ejecución en la evaluación es de 60 s.
- **EX en *train*:** las bases de *test suite* solo cubren las bases de evaluación; en *train*, EX se calcula sobre la
  base SQLite original del diálogo. En SParC dev (S7) se usarán las bases de *test suite* que distribuyen los autores.
- **Riesgo pendiente de comprobar en la implementación (primera tarea de validación):** que las consultas de
  referencia de la muestra, evaluadas como predicciones, den el 100 % en QM, IM y EX (SC-004). Si alguna consulta de
  referencia no se analiza o no se ejecuta, se registra y se informa a la autora antes de seguir; no se modifica la
  métrica.

## R2. Licencia de SParC

- **Decisión:** SParC se usa bajo CC BY-SA 4.0, la licencia que declara su página oficial (yale-lily.github.io/sparc).
  Los datos no se versionan (tamaño); se cita a sus autores, como pide su README.
- **Razón:** confirma el supuesto de la especificación («su licencia permite el uso académico»).

## R3. Proveedor y modelo del MVP

- **Decisión:** SDK oficial `google-genai`; la clave se lee de `GEMINI_API_KEY` en `.env` (raíz del repositorio, ya
  ignorado por git) y nunca se escribe en registros. El modelo se fija en la primera tarea de implementación,
  listando los modelos disponibles para la clave, con estos criterios: un modelo estable (no *preview* ni
  experimental), de la gama de menor coste, que acepte temperatura 0; si el modelo tiene razonamiento interno
  (*thinking*), se fija su presupuesto en el mínimo permitido y sus *tokens* se cuentan como salida. Se registra el
  nombre exacto con su versión.
- **Razón:** el MVP comprueba el arnés, no la eficacia; el modelo base de la tesis se decide en S6 (E7).
- **Alternativas:** fijar ahora un nombre de modelo (no verificable sin la clave; los catálogos cambian).
- **Elección (T036, 2026-11-30, decisión de la autora):** `gemini-2.5-flash-lite` (versión `001` según `arnes models`).
  Es el de menor coste entre los *flash-lite* disponibles para la clave (0,10 USD de entrada y 0,40 USD de salida por
  millón de *tokens*, nivel Standard, aistudio.google.com/docs/pricing, consultada el 2026-11-30), no está obsoleto
  («se seguirá sirviendo hasta nuevo aviso», aistudio.google.com/docs/models) y su razonamiento interno está
  desactivado por defecto (aistudio.google.com/docs/thinking), por lo que no se envía configuración de razonamiento.
  Alternativas consideradas: `gemini-3.5-flash-lite` y `gemini-3.1-flash-lite` (etiqueta «Stable», más caros y con
  razonamiento mínimo pero no nulo). El modelo base de la tesis se decide en S6 (E7).

## R4. Coste: precios, estimación y límite

- **Precios:** `config/precios.toml` con el precio en USD por millón de *tokens* de entrada y de salida de cada
  modelo, la URL de la página oficial de precios y la fecha de consulta. Se completa al fijar el modelo (R3).
- **Estimación previa (FR-010):** como P no usa el SQL previo, su entrada de cada turno se conoce antes de ejecutar;
  los *tokens* de entrada se cuentan con la API de conteo del proveedor (sin coste). Los de salida se estiman con la
  longitud de las consultas de referencia multiplicada por un margen de 1,5, y se informa además la cota superior
  (máximo de *tokens* de salida × número de turnos). Para configuraciones con historial de SQL (S2 en adelante), la
  entrada se estimará con el SQL de referencia como aproximación, declarado como tal.
- **Límite (aclaración 3):** `--budget-usd` es obligatorio; antes de cada llamada se comprueba que el coste acumulado
  más la cota de la llamada no supera el límite. Si la supera, la ejecución se detiene con estado «detenida por
  límite» y puede reanudarse con un límite mayor.
- **Coste real:** a partir de los *tokens* que devuelve el proveedor en cada respuesta.

## R5. Reanudación y reintentos

- **Registro:** un archivo JSONL por ejecución (`runs/<id>/turns.jsonl`), una línea por turno, escrita y sincronizada
  al terminar cada turno; `runs/<id>/run.json` guarda los metadatos y el estado. Al reanudar, se leen los turnos
  registrados, se reconstruye el historial predicho de cada diálogo y se continúa en el primer turno sin registro.
- **Fallos transitorios del proveedor** (límite de uso, 5xx, tiempo de espera): hasta 5 reintentos con espera
  exponencial (2, 4, 8, 16, 32 s); cada reintento se registra y no cuenta como intento del agente. Si se agotan, la
  ejecución se detiene con estado «detenida por error» y es reanudable.
- **Entrada que supera el contexto del modelo:** se detecta con el conteo previo y el turno se registra como fallo
  (`context_overflow`), sin truncar.

## R6. Ejecución del SQL

- **Decisión:** `sqlite3` en modo solo lectura (`file:...?mode=ro`, URI) con un manejador de progreso que corta la
  consulta a los 30 s; se registran filas (hasta 100 en el registro) o el error.
- **Razón:** las bases del *benchmark* no deben modificarse (FR-003); el límite evita bloqueos (caso límite).

## R7. Muestra

- **Decisión (aclaración 5):** semilla 2026; se agrupan los diálogos de *train* por base, se ordenan las bases por
  nombre, se barajan con `random.Random(2026)`, se toman las 20 primeras y de cada una se elige un diálogo con el mismo
  generador. La muestra se guarda en `resultados/muestras/train_s2026_n20.json` (índice en `train.json`, base, número
  de turnos y huella SHA-256 de `train.json`).
- **Razón:** reproducible (SC-005) y verificable aunque cambie el código.

## R8. Esquema en la entrada (aclaración 4)

- **Decisión:** las sentencias `CREATE TABLE` se leen de `sqlite_master` de cada base (incluyen claves primarias y
  foráneas tal como se crearon), se normalizan los espacios y se guardan en caché por base; el mismo texto se entrega
  a todas las configuraciones. Si una base no declara claves foráneas en su DDL, se añaden como comentario SQL las que
  figuran en `tables.json`, para que todas las bases tengan la misma información.
- **Comprobado (T061, 2026-11-30):** ninguna de las 20 bases de la muestra `train_s2026_n20` necesita el complemento
  (`fk_complement_count` = 0); tampoco ninguna de las 166 bases de SParC.

## R9. Prompt de P

- **Decisión:** plantilla fija en inglés (idioma de SParC), versionada en `src/schema_agent/configs/prompts/p.txt`
  con su huella en el registro: instrucción breve («escribe una consulta SQLite que responda a la última pregunta»),
  esquema, preguntas anteriores numeradas, pregunta actual, y la indicación de responder solo con SQL. La respuesta se
  procesa extrayendo el primer bloque de código SQL o, si no hay, el texto completo; si queda vacía, se aplica el caso
  límite de la especificación.
- **Razón:** P es el piso sin ayudas (001/FR-024): sin ejemplos, sin herramientas, sin vinculación.
- **Versión 2 (T070, 2026-11-30, decisión de la autora):** en una ejecución exploratoria con
  `gemini-2.5-flash-lite`, el analizador oficial de QM no pudo procesar 31 de 66 consultas producidas, porque usaban
  `INNER JOIN` y alias de columnas, que la gramática de Spider no admite. Se añade al *prompt* una línea de formato
  («estilo Spider: JOIN, sin alias de columnas»); el código de evaluación no cambia y P sigue sin ejemplos ni
  herramientas.

## R10. Interfaz web local (US4)

- **Decisión:** FastAPI + plantillas Jinja + HTMX (archivo estático copiado, versión fijada) + CSS propio cuyos
  *tokens* (colores en tema claro y oscuro, tipografía, espaciado) proceden del sistema de diseño aprobado. Se sirve
  con `uvicorn` solo en `127.0.0.1` mediante `arnes ui`.
- **Lanzamiento:** la interfaz lanza `arnes run … --yes` como proceso independiente (no dentro del servidor), de modo
  que la ejecución sigue si se cierra la interfaz; un archivo de bloqueo `runs/.lock` (con el PID) impide dos
  ejecuciones a la vez. La estimación se obtiene con la misma función que `arnes estimate`.
- **Avance:** HTMX consulta cada 2 s un parcial que lee `run.json` y cuenta las líneas de `turns.jsonl`; sin WebSocket.
- **Gráficos:** la curva por grupo de turno se dibuja en el servidor como SVG en línea (sin biblioteca de JavaScript),
  con los colores del sistema de diseño y las pautas del *skill* `dataviz`.
- **Pruebas:** `pytest-playwright` con el modelo simulado: recorrido lista → ejecución → diálogo, igualdad de cifras
  con el resumen (SC-008), lanzamiento con límite bajo, detención y reanudación (SC-009), y capturas de cada pantalla
  comparadas con imágenes de referencia que la autora aprueba frente a las maquetas de `ui/maquetas/`; una página de desarrollo `/_componentes` muestra cada componente con datos de ejemplo.
- **Flujo de diseño (fase 15b):** Whiteboard (flujo de pantallas) → Design (*wireframes* y maquetas) → Design System
  (*tokens* y componentes), cada paso con la revisión de la autora; el resultado aprobado (maquetas finales y sistema de diseño) se
  conserva en `ui/`. Fuentes empaquetadas en `ui/static/fonts/` (licencia OFL) para que la interfaz funcione sin red.
- **Alternativas descartadas:** Streamlit o Gradio (aspecto impuesto); React + Vite (segundo lenguaje y compilación);
  Figma, Excalidraw y Storybook (no necesarios: los cubren los artefactos de diseño y Playwright; decisión de la autora,
  2026-11-25).
