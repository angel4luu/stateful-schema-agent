# Artefacto: arnés de evaluación multiturno (SParC)

Arnés de evaluación de *text-to-SQL* conversacional que compartirán las seis configuraciones de la tesis (P, R, A, B1,
B2 y C) y que, en el sprint S1, incluye la configuración de referencia P (una llamada al modelo por turno, sin
ejemplos ni herramientas). Para cada turno de un diálogo de SParC se construye la entrada con el historial **predicho**,
se llama a la configuración, se ejecuta el SQL en la base SQLite y se registra el turno; al final se calculan QM, IM y
EX con el código oficial de evaluación, por grupos de turno (1, 2, 3, 4, > 4), junto con el coste en USD.

En el sprint S2 se añaden cuatro configuraciones mínimas de una sola llamada para validar el estado explícito del
esquema (A0, B1-min, B2-min y C-min; véase «Validación del estado (S2)»), y en S3 un agente mínimo de ejecución y
corrección con y sin estado (A-min y A-min-estado; véase «Agente mínimo (S3)»).

Especificación, plan y decisiones: [`specs/002-mvp-arnes/`](specs/002-mvp-arnes/) (en particular
[`research.md`](specs/002-mvp-arnes/research.md) y [`quickstart.md`](specs/002-mvp-arnes/quickstart.md)). Principios
del proyecto: [`.specify/memory/constitution.md`](.specify/memory/constitution.md).

## Requisitos e instalación

- Linux, Python 3.12 y [`uv`](https://docs.astral.sh/uv/); no se necesita GPU.
- Desde `artefacto/`:

  ```bash
  uv sync                                  # dependencias, incluidas las de desarrollo
  uv run playwright install chromium       # navegador de las pruebas de la interfaz (solo para -m e2e)
  ```

- Clave del proveedor: `GEMINI_API_KEY=...` en el archivo `.env` de la raíz del repositorio (ignorado por git). Sin
  clave, las órdenes que llaman al modelo terminan con un mensaje y sin realizar llamadas; el modelo `simulado`
  funciona sin clave.
- La primera evaluación descarga los datos `punkt_tab` de NLTK, que requiere el código oficial de evaluación.

## Datos externos

SParC (*train* y *dev*, con sus bases SQLite) se descarga de la página de sus autores y se extrae en
`../datos_externos/sparc/extraido/sparc/`, que el arnés solo lee y que no se versiona (tamaño y redistribución). Se descarga de
<https://yale-lily.github.io/sparc> (SHA-256 del archivo: `016f56bf64848301b32265f7c40fe1051dc7c70135f28e31cd9c5f544dbd995b`). Cada muestra registra
la huella SHA-256 del archivo de diálogos del que procede; si la copia local no coincide, la carga falla.

## Órdenes

Todas se ejecutan desde `artefacto/` con `uv run arnes <subcomando>`. El contrato completo (argumentos, efectos,
errores y requisitos) está en [`contracts/cli.md`](specs/002-mvp-arnes/contracts/cli.md).

```bash
# 1. Muestra fija: 20 diálogos de train, uno por base, semilla 2026 (si ya existe, comprueba que es idéntica)
uv run arnes sample --split train --n 20 --seed 2026

# 2. Comprobación del evaluador: las consultas de referencia como predicciones deben dar 100 % en QM, IM y EX
uv run arnes check-gold --sample resultados/muestras/train_s2026_n20.json

# 3. Modelos disponibles para la clave y coste estimado (con su cota superior) antes de ejecutar
uv run arnes models
uv run arnes estimate --config P --sample resultados/muestras/train_s2026_n20.json --model gemini-2.5-flash-lite

# 4. Ejecución con límite de coste obligatorio; pide confirmación salvo con --yes
uv run arnes run --config P --sample resultados/muestras/train_s2026_n20.json \
    --model gemini-2.5-flash-lite --budget-usd 0.10

# 5. Reanudación de una ejecución interrumpida o detenida por el límite (no repite ninguna llamada registrada)
uv run arnes run --config P --sample resultados/muestras/train_s2026_n20.json \
    --model gemini-2.5-flash-lite --budget-usd 0.10 --run-id <run_id>

# 6. Recálculo de las métricas desde el registro, sin llamar al modelo, y comparación con el resumen
uv run arnes metrics --run-id <run_id>

# 7. Interfaz local
uv run arnes ui --port 8000
```

Con `--model simulado` se ejecuta todo el recorrido sin proveedor ni gasto (el modelo simulado devuelve las consultas
de referencia); es el que usan las pruebas. Los precios por millón de *tokens*, con su fuente y fecha, están en
`config/precios.toml`, y los parámetros de decodificación (temperatura 0) quedan registrados en cada ejecución.

## Validación del estado (S2)

Especificación y registro del sprint: [`specs/003-mvp-estado/`](specs/003-mvp-estado/) (registro de ajuste en
[`research.md`](specs/003-mvp-estado/research.md), registro previo en
[`preregistro.md`](specs/003-mvp-estado/preregistro.md)).

| Configuración | Qué añade                                                                                           |
|---------------|-----------------------------------------------------------------------------------------------------|
| `A0`          | *Prompt* de P más el SQL predicho del turno anterior, como texto                                    |
| `B1-min`      | A0 más el bloque de elementos del SQL anterior (tablas, columnas con rol, valores, uniones), sin memoria |
| `B2-min`      | A0 más el estado con memoria (turno de origen y edad; retirada tras θ turnos sin uso)               |
| `C-min`       | B2-min con el esquema restringido a tablas activas, vecinas por clave foránea y candidatas léxicas  |

Los parámetros del estado están congelados en `config/estado.toml` (huella `af272a65…`); la interfaz local muestra las
cuatro configuraciones sin cambios (catálogo tomado del registro de configuraciones). Órdenes nuevas, sin llamar al
modelo salvo `run`:

```bash
uv run arnes parser-check --split train                       # analizador de SQL: ≥ 99 % de las referencias
uv run arnes groups --seed 2026                               # grupos disjuntos de bases: ajuste, confirmación, rescate
uv run arnes sample --split train --group tuning --n 60 --seed 2026
uv run arnes tuning-criterion --runs <ejecuciones> --stage B --reference <EX t≥2> --iteration B1 --annotation-commit <c>
uv run arnes power --a0 <A0> --cmin <C-min> --capacity resultados/muestras/s2_grupos_s2026.json
uv run arnes gate --g1-only --sample resultados/muestras/s2_confirmation_s2026_n364.json
```

Para reproducir la compuerta desde las ejecuciones registradas (sin gasto; los registros `runs/` son locales):

```bash
uv run arnes gate --runs 20261201-222016_A0_train_s2026 20261202-002526_B1-min_train_s2026 \
    20261202-005452_B2-min_train_s2026 20261202-011922_C-min_train_s2026 \
    --robustness 20261202-014416_A0_train_s2026 20261202-022010_B1-min_train_s2026 \
    20261202-025810_B2-min_train_s2026 20261202-051157_C-min_train_s2026
```

Una ejecución nueva de confirmación se lanza con `arnes run --config <c> --prereg specs/003-mvp-estado/preregistro.md`;
la compuerta rechaza las ejecuciones sin esa referencia. Informe versionado:
`resultados/compuerta/s2_confirmation_s2026_n364_gemini-2.5-flash-lite/` (falla G2; véase §4.3 de la tesis).

## Agente mínimo (S3)

Especificación y registro del sprint: [`specs/004-mvp-agente/`](specs/004-mvp-agente/). Diseño 2 × 2 sobre el grupo
de ajuste completo de S2: A0 y C-min sin cambios, y las mismas dos envueltas en un bucle fijo de generación, ejecución
y como máximo una corrección (cuando el SQL falla, agota el tiempo o devuelve cero filas).

| Configuración  | Qué añade                                                                                 |
|----------------|-------------------------------------------------------------------------------------------|
| `A-min`        | A0 + ejecución y una corrección (`src/schema_agent/agentic/`, `StateGraph` de LangGraph)  |
| `A-min-estado` | C-min + el mismo bucle; la corrección recibe el bloque de estado y el subesquema          |

La instrucción de corrección está congelada en `src/schema_agent/agentic/prompts/correccion.txt`. Para reproducir el
informe 2 × 2 desde las ejecuciones registradas (sin gasto; los registros `runs/` son locales):

```bash
uv run arnes factorial --runs 20261202-102726_A0_train_s2026 20261202-104220_C-min_train_s2026 \
    20261202-105516_A-min_train_s2026 20261202-111324_A-min-estado_train_s2026
```

Para una ejecución nueva: `arnes sample --group tuning --n 225 --seed 2026`, `arnes estimate --config A-min …` (incluye
la cota con una corrección por turno) y `arnes run --config A-min … --budget-usd <límite>`. Informe versionado:
`resultados/factorial/s2_tuning_s2026_n225_gemini-2.5-flash-lite/` (`informe.json` e `informe.md`; agente +1,44 pp,
rescate no activado; véase §4.4 de la tesis).

## Esquemas grandes (S4)

Especificación y registro del sprint: [`specs/005-esquemas-grandes/`](specs/005-esquemas-grandes/) (resultados y
decisiones en `research.md`, R11–R23). Cada base de SParC se amplía con tablas de distracción de otras bases hasta unas
20, 50 y 100 tablas; cada nivel es una raíz de datos aparte en `../datos_externos/sparc_ampliado/<nivel>/` (no
versionada) y el SQL de referencia debe devolver lo mismo que en la base original.

```bash
uv run arnes enlarge --level n100                    # construye y comprueba el nivel (repetirlo da las mismas huellas)
uv run arnes check-gold --level n100 --sample resultados/muestras/s2_tuning_s2026_n225.json
uv run arnes estimate --config A-min-estado-col --level n100 --sample <muestra> --model gemini-2.5-flash-lite
uv run arnes run --config A-min-estado-col --level n100 --sample <muestra> --model gemini-2.5-flash-lite --budget-usd <límite>
uv run arnes scale-report --level n100 --runs <A0> <C-min> <A-min> <A-min-estado>   # informe por nivel, sin modelo
uv run arnes efficiency-gate --runs <A-min> <A-min-estado> --prereg specs/005-esquemas-grandes/preregistro.md
```

| Configuración      | Qué añade                                                                                      |
|--------------------|------------------------------------------------------------------------------------------------|
| `A-min-estado-col` | A-min-estado + candidatas por *embeddings*, respaldo al esquema completo y columnas anteriores (`config/estado_col.toml`); configuración del estado desde R21 |

EHR-SeqSQL (exploratorio, solo agregados): `arnes ehrseqsql-import --src ../datos_externos/ehrseqsql/descarga --out
../datos_externos/ehrseqsql/raiz --split test --n 150 --seed 2026`, después `arnes run --data-root
../datos_externos/ehrseqsql/raiz …` y `uv run python resultados/ehrseqsql/agregado.py --a <Ag> --b <Ag+E2> --data-root
../datos_externos/ehrseqsql/raiz` (EX por ejecución; el analizador oficial no lee su SQL).

## Interfaz local

`uv run arnes ui` sirve la interfaz en `http://127.0.0.1:8000` (solo en la propia máquina). Lee los mismos registros
que la línea de órdenes y lanza las ejecuciones como un proceso aparte con la misma orden `arnes run`, de modo que
una ejecución continúa aunque se cierre el navegador. Pantallas ([`contracts/ui.md`](specs/002-mvp-arnes/contracts/ui.md)):

| Pantalla             | Ruta                                 | Uso                                                                    |
|----------------------|--------------------------------------|------------------------------------------------------------------------|
| Ejecuciones          | `/`                                  | Lista filtrable por configuración, con QM, IM, EX y coste              |
| Detalle de ejecución | `/runs/<run_id>`                     | Cifras, curva por grupo de turno, fallos, avance y «Reanudar»          |
| Diálogo              | `/runs/<run_id>/dialogues/<índice>`  | Cada turno: pregunta, consulta producida y de referencia, resultado    |
| Con y sin estado     | `/compare`                           | Cierre del MVP: tokens, coste, EX y gate de Ag+E2 frente a Ag          |
| Conversación         | `/compare/dialogues/<índice>`        | Simulación: Ag, Ag+E2 y comparación, con la respuesta de referencia    |
| Nueva ejecución      | `/new`                               | Estimación del coste y lanzamiento con límite y confirmación           |

La página `/_componentes` (solo desarrollo) muestra cada componente del sistema de diseño con datos de ejemplo. Las
maquetas y el sistema de diseño aprobados están en [`specs/002-mvp-arnes/ui/`](specs/002-mvp-arnes/ui/). La interfaz
no muestra ni registra la clave del proveedor. El par de ejecuciones y la conversación de ejemplo de `/compare` se fijan en
`config/comparacion.toml`; hacen falta sus registros en `runs/`.

## Salidas

| Carpeta                | Versionada | Contenido                                                                      |
|------------------------|------------|--------------------------------------------------------------------------------|
| `runs/<run_id>/`       | No         | Registro completo: `run.json` y `turns.jsonl` (un turno por línea, reanudable) |
| `resultados/<run_id>/` | Sí         | `resumen.json`: métricas, grupos de turno, coste por turno, metadatos y limitaciones |
| `resultados/muestras/` | Sí         | Muestras de diálogos con su semilla y huella                                   |
| `resultados/ajuste/`   | Sí         | Iteraciones del ajuste de S2 (`iteraciones.json`)                              |
| `resultados/compuerta/`| Sí         | Analizador, G1 sin modelo, potencia e informes de las compuertas de S2 y S4    |
| `resultados/factorial/`| Sí         | Informe del diseño 2 × 2 de S3                                                 |
| `resultados/ampliacion/`| Sí        | Manifiestos y comprobación de cada nivel ampliado (S4)                         |
| `resultados/escala/`   | Sí         | Informes de ajuste por nivel (S4)                                              |
| `resultados/exploracion/`| Sí       | Análisis posteriores y gate en CoSQL (S4, R13–R22), sin veredicto oficial      |
| `resultados/ehrseqsql/`| Sí         | Procedencia y resumen agregado de EHR-SeqSQL (sin preguntas, SQL ni filas)     |

Las cifras de la tesis se toman de `resultados/` mediante *scripts*, nunca a mano. Una carpeta de `resultados/` que
contiene un `LEEME.md` corresponde a una ejecución exploratoria, no oficial.

## Pruebas

```bash
uv run pytest                 # unitarias y de integración, con el modelo simulado (sin llamadas al proveedor)
uv run pytest -m e2e          # interfaz con Playwright: recorridos y capturas frente a las referencias aprobadas
ARNES_ACTUALIZAR_REFERENCIAS=1 uv run pytest -m e2e   # regenera las capturas de referencia (requiere nueva aprobación)
```

Las capturas de referencia están en `tests/e2e/snapshots/`; las de la última ejecución, en `tests/e2e/salida/`
(no versionada).

## Código oficial de evaluación

QM, IM y EX se calculan con `test-suite-sql-eval` (código oficial de Spider, SParC y CoSQL), copiado sin modificar en
[`vendor/test_suite_sql_eval/`](vendor/test_suite_sql_eval/) en el *commit* `e97acc5`; la procedencia y la huella de
cada archivo constan en su `PROCEDENCIA.md`. El adaptador `src/schema_agent/metrics/official.py` sustituye en tiempo de
ejecución la conexión que abre el código oficial por una conexión SQLite de **solo lectura**, con el mismo límite de
tiempo; la puntuación no cambia y las bases de SParC no pueden modificarse.

## Licencias de terceros

| Componente                          | Uso                                    | Licencia     | Archivo                                                |
|-------------------------------------|----------------------------------------|--------------|--------------------------------------------------------|
| SParC (Yu et al., 2019)             | Diálogos y bases (no se versiona)      | CC BY-SA 4.0 | Página oficial del conjunto de datos                   |
| `test-suite-sql-eval` (`e97acc5`)   | Cálculo de QM, IM y EX                 | Apache-2.0   | `vendor/test_suite_sql_eval/LICENSE`                   |
| HTMX 2.0.4                          | Interacción de la interfaz             | 0BSD         | `src/schema_agent/ui/static/LICENSE-htmx.txt`          |
| Hanken Grotesk (@fontsource 5.2.8)  | Tipografía de la interfaz              | OFL 1.1      | `src/schema_agent/ui/static/fonts/OFL-hanken-grotesk.txt` |
| IBM Plex Mono (@fontsource 5.2.7)   | Tipografía monoespaciada (SQL, cifras) | OFL 1.1      | `src/schema_agent/ui/static/fonts/OFL-ibm-plex-mono.txt`  |

La procedencia de HTMX y de las fuentes (fuente, fecha de copia y SHA-256) consta en
`src/schema_agent/ui/static/PROCEDENCIA.md`. El código propio del artefacto se publica con licencia MIT
([`../LICENSE`](../LICENSE)).
