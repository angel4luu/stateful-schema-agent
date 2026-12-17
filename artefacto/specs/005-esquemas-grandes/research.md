# Research: 005-esquemas-grandes (sprint S4)

Fase 0 de `speckit-plan`. Cada decisión es de tipo «Ingeniería» (principio II) salvo que se indique otro. Las cifras de
coste y potencia de este documento son **estimaciones de planificación**; las que se citen en la tesis las calcula el
arnés (`arnes estimate`, `arnes power`) y un *script* de cifras.

## R1. Raíz de datos por nivel: una copia de SParC con el mismo formato

- **Decisión:** cada nivel de ampliación es una raíz de datos con la misma estructura que la copia local de SParC
  (`train.json`, `dev.json`, `tables.json`, `database/<db_id>/<db_id>.sqlite`), en
  `datos_externos/sparc_ampliado/<nivel>/` (ignorado por git). Los JSON de diálogos se enlazan a los originales; solo
  cambian `tables.json` y las bases. El nivel original es la raíz por defecto.
- **Razón:** el arnés ya pasa `sparc_root` al ejecutor de 002, al esquema (`get_schema`), a la evaluación oficial
  (`OfficialMetrics`) y a la estimación; con una raíz por nivel, la evaluación oficial, el SQL de referencia y los
  registros no cambian (FR-004).
- **Alternativas:** ampliar el esquema en memoria al construir el *prompt* (la evaluación oficial y la ejecución no lo
  verían, y un SQL que usase una distracción fallaría por tabla inexistente); una sola base unida al estilo SpiderUnion
  (cambiaría todas las bases a la vez y rompería el emparejamiento por nivel).

## R2. La raíz debe llegar a todas las piezas que leen el esquema

- **Hallazgo:** `harness/runner.py`, `metrics/official.py` y `harness/estimate.py` reciben `sparc_root`; pero
  `configs/stateful.py` (C-min) usa `schema_of=get_schema` con la raíz por defecto, `agentic/config.py` construye su
  extractor con `get_schema(db_id)` sin raíz, y las órdenes de análisis de la CLI (`gate`, `factorial`, G1) pasan
  `get_schema` sin raíz.
- **Decisión:** una opción `--level {original,n20,n50,n100}` (y `--data-root` para EHR-SeqSQL) en `run`, `estimate`,
  `metrics` y en los análisis; la CLI resuelve la raíz y la inyecta por los parámetros que ya existen
  (`schema_of=partial(get_schema, root=…)` en C-min, `root=` en `AgenticConfig` y su extractor). El nivel y la huella de
  `tables.json` de la raíz se guardan en `run.json`, y la reanudación se niega si no coinciden.
- **Razón:** no se toca el código congelado de A0, C-min ni del bucle (FR-005): solo cambia lo que la fábrica inyecta.
  La única modificación en `agentic/config.py` es pasar `self.root` al extractor (hoy lo ignora), que no cambia el
  comportamiento en la raíz por defecto; se cubre con una prueba de regresión que reproduce un turno de S3 idéntico.
- **Alternativas:** variable de entorno global (invisible en `run.json` y frágil en las pruebas).

## R3. Construcción de las distracciones (FR-001, FR-002)

- **Decisión:**
  1. **Fuente:** las bases de SParC *train* de los grupos de ajuste y de confirmación (`s2_grupos_s2026.json`), nunca
     las del grupo de rescate ni las de *dev*; se excluye la base destino.
  2. **Orden anidado:** para cada base destino, una permutación con semilla `2026` y el `db_id` destino de las bases
     fuente; se añaden sus tablas en el orden de `tables.json` hasta alcanzar el total del nivel (20, 50, 100 tablas,
     contando las originales). La última base fuente puede entrar parcialmente. Así, el nivel mayor contiene las tablas
     del menor y el orden no depende del nivel.
  3. **Nombres:** `<db_origen>__<tabla>` en minúsculas; columnas sin cambios. Si una base destino ya tiene ≥ el total
     del nivel, no recibe distracciones y se anota.
  4. **DDL:** el `CREATE TABLE` original de la tabla fuente reescrito con `sqlglot` (renombrar la tabla y las tablas
     referidas en sus claves foráneas, que solo pueden apuntar a otras distracciones de la misma base fuente; las que
     apunten a tablas no incluidas se eliminan).
  5. **Datos:** se copian con `ATTACH` e `INSERT … SELECT`, con un tope de 10 000 filas por tabla (en orden de
     `rowid`); las tablas truncadas se anotan en el manifiesto.
  6. **`tables.json`:** la entrada de la base se amplía con las tablas, columnas, tipos y claves foráneas prefijadas,
     manteniendo los índices del formato de Spider para que la evaluación oficial construya sus mapas.
- **Razón:** reproduce el procedimiento de SpiderUnion (Kothyari et al., 2023), mantiene comparables los niveles y no
  introduce claves foráneas hacia las tablas originales que facilitarían o dificultarían la vinculación de forma
  artificial.
- **Alternativas:** tomar tablas sueltas al azar de muchas bases (rompe las claves foráneas de las distracciones y
  produce un esquema menos realista); bases completas sin cortar (el tamaño por nivel variaría mucho entre bases).

## R4. Comprobación del SQL de referencia (FR-003)

- **Decisión:** para cada turno de las muestras usadas, se ejecuta el SQL de referencia en la base original y en la
  ampliada en solo lectura, y se comparan los resultados como en la EX oficial (multiconjunto de filas; orden si el SQL
  tiene `ORDER BY`). Cualquier diferencia detiene la construcción. El informe (`resultados/ampliacion/<nivel>/
  comprobacion.json`) guarda recuentos, huellas y ninguna fila.
- **Razón:** con nombres prefijados no debería haber diferencias; la comprobación lo demuestra en lugar de suponerlo.

## R5. Métrica principal y análisis (FR-007–FR-009, FR-014)

- **Hallazgo:** cada registro de turno ya guarda `input_tokens` sumados sobre todas las llamadas del turno (generación y
  corrección), procedentes de `usage_metadata` de la API; FR-007 no requiere instrumentación nueva salvo el número de
  tablas y columnas del esquema recibido, que se añade a `details`.
- **Decisión:** razón de medias pareada por diálogo, r = Σ tokens(A-min + estado) / Σ tokens(A-min) sobre los turnos de
  la muestra, con intervalo percentil por *bootstrap* de diálogos (10 000 réplicas, semilla 2026), en el mismo
  remuestreo que la diferencia de EX en t ≥ 2. La compuerta (FR-014) exige `r_sup < 0,70` y `ΔEX_inf > −2 pp` en el
  nivel n100, más G1(b) ≥ 95 % y procedencia del 100 %. Es una prueba de intersección-unión: ambas condiciones con
  intervalos al 95 % sin corrección.
- **Razón:** la razón de sumas pondera por turno, como el coste; el *bootstrap* por diálogo respeta la dependencia
  entre turnos, como en S2 y S3.
- **Alternativas:** media de razones por turno (sesgada por turnos cortos); prueba de Wilcoxon (sin intervalo de la
  razón).

## R6. Candidatos de C-min en esquemas grandes (FR-010)

- **Decisión:** se mide primero el recuerdo con los candidatos léxicos congelados (K = 3). Si cae por debajo del 95 %
  en algún nivel del ajuste, se hace una única iteración, anotada antes de ejecutarla, con una de dos variantes, en este
  orden de preferencia: (a) aumentar K dentro del intervalo ya registrado en `estado.toml` ({2, 3, 5}); (b) puntuar
  las tablas por similitud de *embeddings* (modelo de *embeddings* de la API de Gemini, sin GPU ni entrenamiento;
  D-A1), con los vectores de las tablas en caché por nivel. La iteración solo se repite para A-min + estado.
- **Razón:** (a) no añade dependencias ni coste; (b) es lo previsto antes para S4 y la constitución lo admite (D-A1).

## R7. Muestras y potencia (FR-011, FR-013)

- **Ajuste:** la muestra de S3 `s2_tuning_s2026_n225.json` (225 diálogos, 16 bases), sin cambios.
- **Confirmación:** diálogos del grupo de confirmación (capacidad registrada 377 de ≥ 4 turnos y 816 de 3 turnos) que no
  estén en `s2_confirmation_s2026_n364.json`; capacidad restante ≈ 829 (la calcula `arnes sample`).
- **Riesgo de potencia (planificación):** con el error típico del efecto del estado dentro del agente en S3 (IC de
  −1,99 a +4,80 con 225 diálogos, ≈ 1,7 pp), usar los ≈ 829 diálogos daría un error típico ≈ 0,9 pp y, si la diferencia
  verdadera es 0, una potencia de la parte de no inferioridad (δ = 2 pp) del orden del 60 %; si la diferencia es
  positiva, mayor. El valor real se calcula con `arnes power` a partir del ajuste en esquemas ampliados (la correlación
  entre configuraciones puede ser distinta).
- **Decisión:** el registro previo usa toda la capacidad restante salvo que la potencia calculada supere el 80 % con
  menos diálogos. Si queda por debajo del 80 %, se informa a la autora antes del registro previo con dos opciones:
  aceptar la potencia y declararla, o enmendar FR-013 para admitir los diálogos de la confirmación de S2 (que nunca se
  ejecutaron con esquemas ampliados ni con A-min).

## R8. Configuraciones por fase y estimación de coste (FR-017)

- **Ajuste:** A0, C-min, A-min y A-min + estado en n20, n50 y n100 (12 ejecuciones).
- **Confirmación:** A-min y A-min + estado en n100 (2 ejecuciones).
- **Estimación de planificación** (gemini-2.5-flash-lite, 0,10 USD por millón de *tokens* de entrada): con un DDL del
  orden de 80–100 *tokens* por tabla, A0 y A-min reciben ≈ 2k, 5k y 9–10k *tokens* por turno en n20, n50 y n100;
  C-min y A-min + estado, ≈ 1–2k. Ajuste (≈ 780 turnos por ejecución): ≈ 3 USD. Confirmación (≈ 2 700 turnos por
  configuración): ≈ 3–3,5 USD. EHR-SeqSQL (R9): ≈ 0,3 USD. Total del orden de 6–7 USD; la autora fija el límite de cada
  ejecución con la salida de `arnes estimate`.
- **Ventana:** n100 queda muy por debajo de la ventana del modelo; `ContextOverflow` sigue registrándose como turno no
  ejecutado.

## R9. EHR-SeqSQL (FR-015, FR-016)

- **Datos:** repositorio de EHR-SeqSQL (sin licencia declarada) y base `mimic_iii.sqlite` de EHRSQL (CC BY 4.0, valores
  barajados, derivada de MIMIC-III), descargados a `datos_externos/ehrseqsql/` (ignorado). Se anotan URL, fecha y
  SHA-256 en `resultados/ehrseqsql/procedencia.json`.
- **Adaptador:** convierte su partición de prueba aleatoria al formato de SParC (`dev.json` con `database_id`,
  `interaction`, `utterance`, `query`) y genera `tables.json` desde la base, en una raíz de datos propia (R1). Los turnos
  sin SQL de referencia o marcados como sin respuesta se excluyen y se cuentan.
- **Muestra:** 150 interacciones con semilla 2026 (≈ 500 turnos); A-min y A-min + estado.
- **Métricas:** EX y *tokens* por turno; QM e IM solo si el analizador oficial procesa el SQL (`arnes parser-check`
  sobre la partición; si la tasa es < 95 %, solo EX).
- **Versionado:** solo `resultados/ehrseqsql/<id>/resumen_agregado.json` y la procedencia; los `runs/` son locales.
- **Si la descarga exige acceso acreditado o falla:** US4 se omite y se declara.

## R10. Cierre (US5)

- `analysis/src/tesis/cifras_s4.py` (macros `\sCuatro…`) desde `resultados/ampliacion/`, `resultados/escala/` y
  `resultados/ehrseqsql/`; regla `make cifras-s4`; figura de *tokens* por turno y EX por nivel con el estilo común.
- Las cifras de diseño escritas en la §4.5 de la tesis (niveles, margen, reducción) se sustituyen por macros del
  registro previo.

## R11. Informe de ajuste por nivel (T029; muestra `s2_tuning_s2026_n225.json`, 225 diálogos, 780 turnos)

| Nivel | *Tokens* de entrada por turno A-min → A-min-estado | Razón [IC 95 %] | Reducción | ΔEX t ≥ 2 [IC 95 %] | G1(b) |
|-------|-----------------------------------------------------|-----------------|-----------|---------------------|-------|
| n20   | 1742,3 → 971,0                                      | 0,5573 [0,5455; 0,5695] | 44,27 % | +0,90 pp [−2,28; +4,12] | 98,02 % |
| n50   | 4196,0 → 1722,1                                     | 0,4104 [0,4007; 0,4204] | 58,96 % | +0,36 pp [−2,71; +3,44] | 97,30 % |
| n100  | 8734,7 → 3030,7                                     | 0,3470 [0,3371; 0,3569] | 65,30 % | +1,26 pp [−1,82; +4,46] | 96,94 % |

- Referencias de una sola llamada (*tokens* por turno; EX t ≥ 2): n20 A0 1592,4 (61,44 %), C-min 897,0 (63,78 %); n50 A0
  3870,3 (63,06 %), C-min 1633,3 (63,96 %); n100 A0 7909,8 (60,36 %), C-min 2937,8 (61,98 %).
- Procedencia del estado: 100 % en los tres niveles. FR-010: G1(b) ≥ 95 % en todos los niveles; la autora mantiene
  los candidatos léxicos (T030).
- Lectura (ajuste, sin veredicto): en n100 la reducción supera el 30 % y el límite inferior de ΔEX queda dentro del
  margen de −2 pp; en n50 y n20 el límite inferior queda fuera del margen (niveles descriptivos).

## R12. Confirmación en n100 (T039; registro previo `aceb157`, muestra `s4_confirmation_s2026_n829.json`, 829 diálogos, 2503 turnos)

Veredicto de la compuerta: **no superada** (`resultados/compuerta/s4_s4_confirmation_s2026_n829_gemini-2.5-flash-lite/`).
Se anota tal como sale, sin cambiar criterios ni repetir ronda (SC-004; registro previo, §7).

| Criterio               | Valor                                                  | Umbral   | Resultado |
|------------------------|--------------------------------------------------------|----------|-----------|
| Eficiencia             | Razón 0,3886 [IC 95 %: 0,3826; 0,3953] (reducción 61,14 %) | < 0,70   | cumple    |
| No inferioridad        | ΔEX t ≥ 2 −1,31 pp [IC 95 %: −3,28; +0,66]             | > −2 pp  | no cumple |
| G1(b) de A-min-estado  | 95,09 %                                                | ≥ 95 %   | cumple    |
| Procedencia del estado | 100 %                                                  | 100 %    | cumple    |

- *Tokens* de entrada por turno: A-min 8546,3 → A-min-estado 3321,2; coste 2,1781 → 0,8703 USD.
- Secundarios, sin veredicto: EX t ≥ 2 65,59 % (1098/1674) → 64,28 % (1076/1674); la diferencia viene sobre todo de
  t = 3 (67,91 % → 65,50 %); t = 2 casi igual (63,69 % → 63,57 %); t = 1 idéntico (73,94 %, el estado aún no actúa).
  QM 49,30 % → 50,26 %; IM 21,47 % → 22,20 %; EX global 68,36 % → 67,48 %; errores de ejecución 20 → 50.
- Lectura: la reducción de *tokens* se confirma con holgura; la no inferioridad de EX no se demuestra: el IC incluye
  0 (no hay pérdida significativa) pero también pérdidas mayores que el margen de 2 pp. La eficiencia del estado en
  esquemas grandes se reporta como **no confirmada** (registro previo, §7). G1(b) queda justo sobre el umbral
  (95,09 %) y los errores de ejecución suben; si las pérdidas se concentran en turnos con tablas ausentes del
  subesquema queda como análisis posterior, etiquetado como tal.
- **Análisis posterior** (sin veredicto; `arnes loss-analysis`, `perdidas.{json,md}` en la carpeta de la compuerta):
  en los 1592 turnos t ≥ 2 con subesquema completo, EX 66,2 % → 66,5 % (90 perdidos, 95 ganados, neto +5); en los 82
  con una tabla necesaria fuera del subesquema, 53,7 % → 20,7 % (30 perdidos, 3 ganados, neto −27), que explican toda
  la diferencia (neto −22). En 23 de esos 30 perdidos el SQL final falla con `no such column`; la corrección ve el
  mismo subesquema y no lo arregla, y el respaldo de esquema completo no se activa en ningún turno perdido. Las 89
  tablas ausentes: 48 nuevas en el turno (candidatas léxicas) y 41 presentes en referencias anteriores (estado).

## R13. Exploración posterior: corrección con el esquema completo en bases no vistas (T053–T055; sin veredicto)

Plan fijado antes de ejecutar (decisión de la autora, 2026-12-03). No cambia el veredicto de R12 ni sustituye a la
evaluación de H1 en SParC *dev*; sirve para decidir si el cambio pasa al diseño del agente completo (S5).

- **Datos:** las 49 bases del grupo de rescate de 003, no vistas por ningún ajuste ni confirmación, ampliadas a n100 en
  una raíz aparte (`arnes enlarge --level n100 --targets rescue`; 3226 turnos de referencia, 0 diferencias). Muestra
  `s2_rescue_s2026_n815.json`: el grupo completo, 815 diálogos, 2659 turnos.
- **Configuraciones:** A-min, A-min-estado (congeladas) y A-min-estado-esq (corrección con el *prompt* de A0, esquema
  completo); `gemini-2.5-flash-lite`; una ejecución por configuración (reanudar no cuenta como otra).
- **Medidas** (`loss-analysis`, mismo *bootstrap* pareado de la compuerta): razón de *tokens* y ΔEX t ≥ 2 de cada
  variante con estado frente a A-min; EX en los turnos con una tabla necesaria fuera del subesquema.
- **Lectura acordada antes de ver los datos:** el cambio pasa al diseño de S5 si, frente a A-min, A-min-estado-esq
  (1) mantiene el límite superior de la razón por debajo de 0,70, (2) tiene ΔEX t ≥ 2 puntual ≥ 0 pp y mayor que el de
  A-min-estado, y (3) recupera EX en los turnos con tabla ausente (diferencia frente a A-min más pequeña que la de
  A-min-estado). El límite inferior frente a −2 pp se informa sin decidir: con 815 diálogos la probabilidad de
  superarlo es ≈ 52 % si la diferencia verdadera es 0 y ≈ 86 % si es +1 pp (aproximación normal con el error típico de
  la confirmación), de modo que no se exige.
- **Gasto:** `estimate` sobre la muestra en la raíz de rescate: A-min 2,1433 USD (cota 6,5265), A-min-estado 0,8084
  (3,8567), A-min-estado-esq 0,8084 sin contar correcciones (5,1916). Límites (≈ 1,6 × la estimación, aprobados por la
  autora; A-min-estado-esq con margen para las correcciones con el esquema completo): 3,45, 1,30 y 1,60 USD.

**Resultado (2026-12-03; `resultados/exploracion/rescate_n100/`; sin veredicto).** Ejecuciones completas (2659 turnos):
A-min `20261203-103152` (2,3007 USD), A-min-estado `20261203-114448` (0,8541), A-min-estado-esq `20261203-125728`
(0,9819); cortes por `ConnectError` reanudados con `--run-id`.

| Frente a A-min (1844 turnos t ≥ 2) | A-min-estado | A-min-estado-esq |
|---|---|---|
| Razón de *tokens* [IC 95 %] | 0,3605 [0,3551; 0,3665] | 0,4172 [0,4074; 0,4273] |
| ΔEX t ≥ 2 (pp) [IC 95 %] | −1,08 [−2,93; +0,71] | −0,38 [−2,10; +1,31] |
| Neto de turnos (ganados − perdidos) | −20 (89 − 109) | −7 (88 − 95) |
| Subesquema completo: EX A-min → variante | 64,4 → 64,3 % | 64,3 → 64,3 % |
| Falta una tabla: EX A-min → variante | 52,5 → 22,0 % (59 turnos) | 51,9 → 38,5 % (52 turnos) |
| Errores de ejecución (todos los turnos; A-min: 4) | 17 | 6 |

EX t ≥ 2: A-min 63,99 %, A-min-estado 62,91 %, A-min-estado-esq 63,61 %.

Lectura según lo fijado antes de ver los datos: (1) cumple (límite superior de la razón 0,4273 < 0,70); (3) cumple (en
los turnos con tabla ausente, la distancia a A-min baja de 30,5 a 13,4 pp); (2) **no cumple por completo**: ΔEX mejora
(−1,08 → −0,38 pp) pero sigue por debajo de 0. El límite inferior queda en −2,10 pp. Por la regla acordada el cambio
no pasa sin más al diseño de S5; la decisión es de la autora. La pérdida que queda está en turnos con tabla ausente
cuyo SQL se ejecuta sin error (7 de 8 perdidos), donde la corrección no se dispara: apunta al recuerdo del subesquema
(análisis posterior).

## R14. Subesquema ampliado: plan fijado antes de ejecutar (T056–T058; sin veredicto)

**Por qué.** La pérdida de EX viene de turnos con una tabla necesaria fuera del subesquema (R12, R13). Reproducción sin
modelo con el historial registrado (`arnes recall-replay`; `resultados/exploracion/subesquema/`), G1(b) en %:

| Profundidad : candidatas | ajuste (225) | confirmación (829) | bases nuevas (815) |
|--------------------------|--------------|--------------------|--------------------|
| 1 : 3 (actual)           | 96,94        | 95,09              | 96,80              |
| 1 : 5                    | 98,02        | 95,87              | 97,34              |
| 2 : 3                    | 98,20        | 97,97              | 98,21              |
| 2 : 5                    | 98,74        | 98,44              | 98,43              |

Es una aproximación (con otros parámetros el historial habría cambiado) y las tres muestras ya se han mirado para
elegir, de modo que ninguna sirve como confirmación limpia de este cambio.

**Configuración** (decisión de la autora, 2026-12-03): `A-min-estado-amp` = A-min-estado-esq (corrección con el esquema
completo) con `neighbour_depth = 2` y `candidates_k = 5` (`config/estado_amp.toml`); `config/estado.toml` no cambia.

**Ejecución:** una, sobre `s2_tuning_s2026_n225.json` en n100 (780 turnos), emparejada con la de A-min ya registrada
(`20261202-175141`). `estimate`: 0,2375 USD sin correcciones (cota 1,5234); límite 0,50 USD.

**Lectura fijada antes de ver los datos:** se continúa si (1) la razón de *tokens* de entrada frente a A-min es ≤ 0,50,
(2) G1(b) ≥ 98 % y (3) la exactitud no es claramente peor: ΔEX t ≥ 2 puntual ≥ −2 pp y límite superior del IC ≥ 0. Esta
muestra no permite demostrar paridad (error típico de ΔEX ≈ 1,6 pp). Si alguna condición falla, no se sigue ajustando:
H1 se reporta como compromiso (reducción de *tokens* y diferencia de EX con su intervalo), sin compuerta.

**Resultado (2026-12-03; `20261203-155004_A-min-estado-amp_train_s2026`, 780 turnos, 0,2892 USD).** Frente a A-min
(`resultados/exploracion/ampliado_ajuste/`): (1) razón de *tokens* 0,4076 [0,3918; 0,4238] ≤ 0,50, cumple; (2) G1(b)
548/555 = 98,74 % ≥ 98 %, cumple; (3) ΔEX t ≥ 2 −1,08 pp [−4,37; +2,22], cumple. Las tres condiciones se cumplen.

Comparación añadida después de ver el resultado (no estaba en la lectura fijada): frente a A-min-estado en la misma
muestra (`ampliado_vs_estado_ajuste/`), ΔEX t ≥ 2 −2,34 pp [−4,82; 0,00], 17 % más *tokens* (razón 1,1746) y, en los
turnos con subesquema completo, 66,4 → 63,9 %. A-min-estado daba frente a A-min +1,26 pp [−1,82; +4,46] en esta muestra
(`estado_ajuste/`). El subesquema ampliado recupera tablas (17 → 7 turnos incompletos) y reduce los errores de
ejecución, pero no mejora la exactitud: es peor que la configuración anterior en la estimación puntual. Las
condiciones fijadas comparaban solo con A-min y no detectaban esto.

## R15. Candidatas por *embeddings*: solo recuerdo del subesquema (posterior a la compuerta; sin veredicto)

- **Motivo:** el análisis posterior muestra que la mayoría de las tablas ausentes no comparte ninguna palabra con la
  pregunta. FR-010 preveía *embeddings* solo si el recuerdo caía por debajo del 95 % (fue 95,09 %): probarlos ahora es
  una enmienda posterior a la compuerta y se declara como tal. No cambia el veredicto de R12.
- **Método:** `recall-replay` sobre el historial registrado de A-min-estado (ajuste, confirmación y rescate, n100), con
  profundidad 1 y K = 3 como la configuración congelada; las candidatas léxicas se **sustituyen** (no se suman) por las
  tres tablas de mayor similitud coseno. No se genera SQL.
- **Modelo:** `gemini-embedding-001`, 768 dimensiones normalizadas, `RETRIEVAL_QUERY` para la pregunta y
  `RETRIEVAL_DOCUMENT` para la tabla. Texto de la tabla: su nombre y los de sus columnas (la misma información que usa
  la coincidencia léxica; sin contenido de la base). Precio 0,15 USD por millón de *tokens* de entrada.
- **Variantes:** E1 = pregunta del turno; E2 = preguntas anteriores del diálogo y la del turno.
- **Lectura fijada antes de ejecutar:** se elige en el ajuste la variante con menos turnos incompletos (a igualdad,
  E1). Mejora con claridad si la elegida reduce los turnos incompletos al menos en un tercio frente a la léxica en
  confirmación **y** en rescate (no usados para elegirla). Si no, se descartan los *embeddings*.
- **Límite:** 0,10 USD.

**Resultado (2026-12-03; `resultados/exploracion/embeddings/`; cota de gasto ≤ 0,06 USD).** Turnos t ≥ 2 con alguna
tabla necesaria fuera del subesquema (d = 1, K = 3):

| Muestra (turnos t ≥ 2) | Léxica | E1 (pregunta) | E2 (con historial) |
|---|---|---|---|
| Ajuste (555) | 17 | 14 | 17 |
| Confirmación (1671) | 82 | 49 (−40 %) | 45 |
| Rescate (1844) | 59 | 34 (−42 %) | 39 |

Se elige E1 en el ajuste; reduce los turnos incompletos más de un tercio en confirmación y en rescate: mejora con
claridad según la lectura fijada. Con el mismo número de candidatas, las tablas por turno suben poco (3,09 → 3,28 en
confirmación). Es solo recuerdo, desde el historial registrado; el efecto en EX no está medido.

## R16. A-min-estado-emb: candidatas por *embeddings* y escalado al esquema completo (posterior a la compuerta)

- **Configuración:** genera como A-min-estado, pero con las tres candidatas de E1 (R15) en lugar de las léxicas. Ejecuta
  el SQL; si da error, se agota el tiempo o devuelve cero filas, descarta el intento y responde el turno con A-min
  completo (A0 con el esquema completo y su corrección). Sin corrección sobre el subesquema. Se eligió por el análisis
  posterior de la confirmación y del rescate (la simulación del escalado con las respuestas registradas de A-min daba
  razón 0,51 y ΔEX +0,66 pp [−1,07; +2,39] en confirmación): está ajustada a esos datos y no prueba nada por sí sola.
- **Ejecución:** muestra de ajuste n100 (`s2_tuning_s2026_n225.json`), pareada con A-min `20261202-175141` y
  A-min-estado `20261202-175417`; límite 0,50 USD de generación y 0,05 USD de *embeddings*.
- **Lectura fijada antes de ejecutar:** se pasa a una confirmación con registro previo en datos no usados (compuerta de
  FR-014 sin cambios: razón < 0,70 y límite inferior de ΔEX > −2 pp) solo si en el ajuste, frente a A-min, (1) el
  límite superior de la razón de *tokens* es < 0,70; (2) ΔEX t ≥ 2 puntual ≥ 0; (3) G1(b) ≥ 95 %. Se informa también
  la comparación con A-min-estado. Si falla alguna, se dejan las variantes y H1 se informa como compromiso.

**Resultado (2026-12-03; `20261203-201715_A-min-estado-emb_train_s2026`, 780 turnos, 0,3238 USD; *embeddings* ≤ 0,01
USD).** Frente a A-min (`resultados/exploracion/emb_ajuste/`): (1) razón 0,4574 [0,4268; 0,4898] < 0,70, cumple;
(2) ΔEX t ≥ 2 −0,36 pp [−3,16; +2,57], **no cumple** (puntual < 0); (3) G1(b) 540/555 = 97,30 %, cumple. Según la
lectura fijada, se dejan las variantes. Frente a A-min-estado en la misma muestra: −1,62 pp [−4,15; +0,74] y razón
1,3183. Los 15 turnos con tabla ausente ya no pierden frente a A-min (20,0 % en ambas); los 29 perdidos y 27 ganados
están todos en turnos con el subesquema completo y la primera consulta sin error: la diferencia restante no viene de
tablas ausentes, y las cuatro variantes con estado quedan entre −1,08 y +1,26 pp de A-min en esta muestra, dentro del
ruido de muestreo (IC de ± 3 pp).

## R17. Por qué A-min-estado-emb no supera a A-min en EX (análisis posterior, sin gasto)

Scripts y salidas en `resultados/exploracion/columnas/` (desde los registros; sin llamar al modelo).

- **Ruido de base:** el acierto de un turno t ≥ 2 cambia en el 9,4–12,1 % de los turnos entre ejecuciones de A-min que
  solo difieren en las tablas de distracción; entre A-min y A-min-estado-emb cambia en el 10,1 %. Casi toda la
  diferencia turno a turno es de ese orden.
- **Causa sistemática restante: menos columnas.** Con estado, el modelo devuelve menos columnas que la referencia con
  más frecuencia que A-min en todas las muestras (p. ej., 11,7 % frente a 9,5 % en el ajuste n100). En los turnos
  perdidos frente a A-min esto ocurre 13, 21 y 21 veces (ajuste, confirmación, rescate) y al revés solo 2, 2 y 1:
  neto −1,98, −1,14 y −1,08 pp. Ejemplo: «When did these festivals occur?» → referencia `festival_name, year`;
  A-min conserva el nombre y la configuración con estado devuelve solo `year`.
- **Hipótesis (no probada):** la instrucción del bloque de estado («Reuse them only when the current question refers
  back to earlier results, and follow the current question if they conflict») lleva al modelo a seleccionar solo lo
  que nombra la pregunta. En parte es una convención de anotación de SParC (en el seguimiento se conservan las
  columnas anteriores), que EX penaliza.
- **Lectura:** las tablas ausentes (resueltas por R15–R16) y las columnas omitidas explican la pérdida observada; la
  segunda es de magnitud similar a la diferencia que la compuerta no admitía.

## R18. A-min-estado-col: conservar las columnas anteriores (posterior a la compuerta; decisión de la autora)

- **Decisión:** la autora pide continuar pese a la regla de R16 (parar las variantes). Se declara como decisión
  posterior: la causa de R17 se encontró en las mismas muestras en que se prueba.
- **Cambio único** frente a A-min-estado-emb: la instrucción del bloque de estado (`config/estado_col.toml`), que pide
  conservar las columnas seleccionadas antes cuando la pregunta se refiere a los mismos elementos y añadir las nuevas,
  salvo que pida sustituirlas.
- **Ejecución:** ajuste n100, pareada con A-min `20261202-175141` y A-min-estado-emb `20261203-201715`; límite 0,50 USD.
- **Lectura fijada antes de ejecutar:** frente a A-min, (1) límite superior de la razón < 0,70; (2) ΔEX t ≥ 2 puntual
  ≥ 0; (3) G1(b) ≥ 95 %; y (4) el porcentaje de turnos t ≥ 2 con menos columnas que la referencia baja frente a
  A-min-estado-emb (12,1 %). Si se cumplen, el siguiente paso es una sola confirmación con registro previo en datos no
  usados y la compuerta de FR-014 sin cambios; si no, H1 se informa como compromiso.

**Resultado (2026-12-04; `20261203-234615_A-min-estado-col_train_s2026`, 780 turnos, 0,3343 USD).** Frente a A-min
(`resultados/exploracion/col_ajuste/`): (1) razón 0,4718 [0,4402; 0,5048] < 0,70, cumple; (2) ΔEX t ≥ 2 +1,62 pp
[−1,40; +4,79], cumple; (3) G1(b) 540/555 = 97,30 %, cumple; (4) turnos con menos columnas que la referencia 9,5 %
(12,1 % en A-min-estado-emb; 9,5 % en A-min), cumple, y los turnos con más columnas no suben (3,2 %; A-min 4,1 %).
Las cuatro condiciones se cumplen. Frente a A-min-estado-emb: +1,98 pp [−0,73; +4,84], razón 1,0314; frente a
A-min-estado: +0,36 pp [−2,73; +3,45], razón 1,3597.

Potencia para la confirmación (planificación, error típico escalado desde el ajuste, 1,56 pp con 555 turnos):
con los no usados de train (789 turnos) se supera la compuerta si la estimación es > +0,57 pp (probabilidad 33 / 63 /
78 % si la diferencia verdadera es 0 / +1 / +1,6 pp); con SParC dev y los no usados (1570 turnos), si es > −0,18 pp
(58 / 90 / 97 %). La estimación del ajuste está sesgada al alza (se eligió la configuración en esa muestra).

## R19. A-min-estado-col en las muestras de confirmación y de rescate (comprobación previa; sin veredicto)

- **Motivo:** antes de la confirmación definitiva, comprobar la configuración en datos que no se usaron para elegirla.
  Las muestras de confirmación (`s4_confirmation_s2026_n829.json`, n100) y de rescate (`s2_rescue_s2026_n815.json`,
  49 bases no vistas) sirvieron para diagnosticar las causas (R12, R17), no para elegir A-min-estado-col. No sustituyen
  a la compuerta: la de R12 sigue sin superarse.
- **Ejecución:** pareada con A-min `20261202-230656` (confirmación) y `20261203-103152` (rescate); límite 1,50 USD por
  muestra (3,00 USD en total).
- **Lectura fijada antes de ejecutar** (las dos muestras juntas, 3518 turnos t ≥ 2, frente a A-min): se pasa a la
  confirmación definitiva solo si (1) ΔEX t ≥ 2 puntual ≥ 0, (2) límite inferior del IC 95 % > −2 pp y (3) el
  porcentaje de turnos con menos columnas que la referencia no supera el de A-min en más de 0,5 pp. Si falla alguna,
  se deja de iterar y H1 se informa como compromiso. Se informan también las muestras por separado.
- **Resultado** (`resultados/exploracion/r19/r19.json`, mismo *bootstrap* pareado por diálogo que la compuerta;
  confirmación `20261204-002758`, rescate `20261204-025520`):

  | Muestra | Diálogos | Razón de *tokens* [IC 95 %] | ΔEX t ≥ 2 [IC 95 %] | Menos columnas, A-min → col |
  |---|---|---|---|---|
  | Confirmación | 829 | 0,5127 [0,4936; 0,5329] | +1,85 pp [+0,36; +3,40] | 6,3 % → 6,4 % |
  | Rescate | 815 | 0,4769 [0,4575; 0,4971] | +0,38 pp [−1,30; +2,05] | 4,2 % → 4,7 % |
  | Agrupado (3518 turnos t ≥ 2) | 1644 | 0,4943 [0,4803; 0,5087] | +1,08 pp [−0,06; +2,23] | 5,2 % → 5,5 % |

- **Lectura:** se cumplen las tres condiciones en el agrupado: (1) +1,08 ≥ 0, (2) −0,06 > −2 y (3) +0,3 pp ≤ 0,5 pp.
  Se puede pasar a la confirmación definitiva con registro previo; la muestra la decide la autora. La comprobación no
  es la compuerta: sus muestras ya se habían usado en el diagnóstico.

## R20. Sin confirmación adicional en S4; A-min-estado-col pasa a S5 (decisión de la autora, 2026-12-04)

- **Decisión:** no se ejecuta otra confirmación en S4. Se valoraron tres opciones: (1) ninguna; (2) los diálogos de
  *train* no usados (790 turnos t ≥ 2, todos de 2 turnos; con la variabilidad de R19, se supera solo si la estimación
  es > +0,42 pp, probabilidad 37 / 53 / 68 % si la diferencia verdadera es 0 / +0,5 / +1 pp); (3) SParC *dev* y los no
  usados (1571 turnos). La autora elige (1).
- **Motivo:** *dev* es el conjunto de la evaluación final de S8 (`009-evaluacion`, SParC original y ampliado); usarlo
  ahora haría que S5–S7 se diseñaran conociendo su comportamiento. La opción (2) es casi un sorteo y añadiría poco a R19.
- **Consecuencias:** la compuerta de S4 (R12) queda como no superada; R13–R19 se informan como análisis posterior
  declarado; A-min-estado-col (`config/estado_col.toml`) es la configuración del estado que pasa a S5–S8, y H1 se decide
  en S8 con registro previo en *dev*. *Dev* sigue sin tocar: no se ejecutó nada sobre él.
- **Material preparado para S8** (commit `b172e1f`): raíz `sparc_ampliado_dev/n100` (`arnes enlarge --targets dev`;
  20 bases, 1919 distracciones, 0 diferencias en 1203 referencias), muestras `r20_*.json`, cálculo agrupado
  `resultados/exploracion/r20/compuerta.py` y el borrador `preregistro_r20.md`, marcado como no ejecutado.

## R21. Gate de A-min-estado-col en CoSQL train ampliado: superado (2026-12-06)

- **Registro previo:** `preregistro_r21.md` (commit `8a07ba2`), aprobado por la autora; muestra
  `r21_cosql_s2026_n900.json` (900 diálogos, 3087 turnos) en la raíz `cosql_ampliado/n100`; criterios de FR-014 sin
  cambios. No es una segunda ronda de la compuerta de S4: R12 sigue no superada.
- **Ejecuciones:** A-min `20261204-141158_A-min_train_s2026` (2,7921 USD, límite 4,00; reanudada con `--run-id` tras el
  corte del 2026-12-04) y A-min-estado-col `20261206-173146_A-min-estado-col_train_s2026` (1,4541 USD, límite 2,00;
  un corte por `ConnectError` reanudado con `--run-id`). *Embeddings* dentro de la cota de 0,05 USD por ejecución.
- **Resultado** (`resultados/exploracion/r20/compuerta.py`, salida en `resultados/exploracion/r21/compuerta.json`):
  razón de *tokens* 0,5098 [0,4887; 0,5314] (reducción 49,0 %); ΔEX t ≥ 2 +1,14 pp [−0,27; +2,55]; G1(b) 99,04 %;
  procedencia 100 %. Se cumplen los cuatro criterios: **gate superado**.
- **Consecuencia** (§ 8 del registro previo): A-min-estado-col (`config/estado_col.toml`) queda como configuración del
  estado de la tesis para S5–S8, con un gate superado en datos independientes. H1 se sigue decidiendo en S8 sobre SParC
  *dev*, que no se tocó.

## R22. Análisis posterior de R21: sin nueva variante en S4; la herencia sobrante pasa a S5 (decisión de la autora, 2026-12-07)

- **Análisis** (posterior a R21, sin veredicto, 0 USD; solo registros de las dos ejecuciones): `arnes loss-analysis`
  (`resultados/exploracion/r21/perdidas/`) y `resultados/exploracion/r21/sobreherencia.py` (`sobreherencia.json`, solo
  agregados), sobre 2187 turnos t ≥ 2.
- **Tablas ausentes, casi resueltas:** 21 turnos con una tabla necesaria fuera del subesquema; en el resto (2166), EX
  64,2 → 65,4 % (81 perdidos, 108 ganados). Ningún turno perdido pasa por el respaldo del esquema completo.
- **Intercambios, no un defecto de col:** 82 de los 83 perdidos ejecutan sin error; las diferencias (JOIN, condiciones,
  columnas) aparecen en ambos sentidos.
- **Herencia sobrante, común a ambas configuraciones:** el SQL conserva una tabla o condición del turno anterior que la
  referencia no tiene en el 31,54 % de los errores de A-min-estado-col (241/764) y en el 30,16 % de los de A-min
  (238/789); heurística por expresiones regulares.
- **Dónde gana col:** en turnos con una expresión que remite a turnos anteriores, ΔEX +2,06 pp (776 turnos); en el resto,
  +0,64 pp (1411). Reiniciar el estado sin esa expresión no sirve: la referencia arrastra contexto en el 28,42 % de esos
  turnos.
- **Decisión:** no se abre otra variante ni otro gate en S4 (los ≈ 1019 diálogos elegibles de CoSQL no usados quedan
  sin tocar). A-min-estado-col sigue como configuración del estado, con R21. La herencia sobrante tras un cambio de tema
  entra como requisito de diseño de S5 y se aplica a A y a C por igual, para no mezclar el efecto del estado con un
  *prompt* mejor. En S8 el objetivo declarado es la no inferioridad de EX con reducción de *tokens*; una mejora de EX
  se informaría si se diera, sin buscarla.

## R23. EHR-SeqSQL: Ag y Ag+E2 en un esquema clínico de 17 tablas (US4, T040–T043; exploratorio, sin veredicto, 2026-12-07)

- **Datos** (R9): `data.json` de EHR-SeqSQL (sin licencia declarada) y `mimic_iii.sqlite` de EHRSQL (CC BY 4.0),
  descargados el 2026-12-07 sin acceso acreditado; URL y SHA-256 en `resultados/ehrseqsql/procedencia.json`. La base
  tiene 17 tablas, 113 columnas y 25 claves foráneas declaradas, no las 26 tablas que daba la especificación (corregido
  en `spec.md`).
- **Desviaciones del plan:** (1) el SQL ejecutable está en `seqsql`; `sql` lleva `PREV_RESULTk`/`PREV_QUERYk` y no se
  ejecuta (la descripción del repositorio los intercambia). (2) La raíz se escribe como `train.json` (partición del
  arnés), para que ningún identificador de ejecución diga `dev`: el dev de SParC sigue sin tocar. (3) Se ejecutan Ag
  (A-min) y Ag+E2 (A-min-estado-col), la configuración del estado tras R21, en lugar de A-min-estado (decisión de la
  autora, 2026-12-07). (4) El analizador oficial no lee buena parte del SQL (funciones de ventana, `datetime(...)`): la
  referencia como predicción da 40,4 % por el camino habitual, así que solo se informa EX, recalculada con
  `OfficialMetrics.score_ex` (el mismo `eval_exec_match` sin analizar la referencia; referencia contra sí misma 100 %).
  El analizador del estado lee el 99,91 % de las referencias elegibles (2176/2178) y el 100 % de la muestra.
- **Muestra:** `ehrseqsql_test_s2026_n150.json`, 150 de las 596 interacciones de la partición aleatoria de prueba con
  2 o más turnos (649 en total; ningún turno sin SQL), 535 turnos (385 con t ≥ 2).
- **Resultado** (`resultados/ehrseqsql/agregado.py` → `s2026_n150/resumen_agregado.json`): EX t ≥ 2 de 42,08 %
  [35,73; 48,49] en Ag y 41,56 % [35,34; 47,76] en Ag+E2; ΔEX −0,52 pp [−4,52; +3,22]. Razón de *tokens* 1,137
  [1,083; 1,189]: Ag+E2 usa un 13,7 % **más** de entrada por turno, aunque su subesquema tiene 11,5 tablas de media
  frente a 17.
- **Lectura:** con 17 tablas apenas hay esquema que recortar, y el respaldo al esquema completo cuando la primera consulta
  devuelve cero filas se activa en 152 de 535 turnos (1,85 llamadas por turno frente a 1,49); en este dominio el 17 %
  de las respuestas de referencia (89 turnos) no tiene filas. La EX se mantiene en un dominio y un SQL distintos de
  SParC. Coherente con S3: el ahorro del estado depende del tamaño del esquema. El respaldo por cero filas queda
  anotado para S5 como parámetro dependiente del dominio; no se cambia nada en S4.
- **Limitaciones:** 634 referencias usan `current_time` (se ejecutan en el mismo momento que la predicción); muestra
  pequeña e intervalos amplios; *train* de EHR-SeqSQL no se usó para ajustar.

## Ejecuciones

| Tarea | Fecha      | Resultado (salida de `arnes`)                                                                                       | Gasto |
|-------|------------|---------------------------------------------------------------------------------------------------------------------|-------|
| T021  | 2026-12-02 | `enlarge` n20/n50/n100 para 91 bases: 1355, 4079 y 8629 distracciones (30, 124 y 259 truncadas); 5799 turnos de 1931 diálogos sin diferencias (16 referencias fallan igual en ambas bases); reconstrucción con huellas idénticas; `check-gold` de la muestra de ajuste al 100 % (QM, IM, EX) en original, n20, n50 y n100. Tablas por base: n20 de 20 a 26 (una base ya tenía 26 y no se amplía), n50 y n100 exactas; columnas medias ≈ 104, 269 y 541 (manifiestos) | 0 |
| T026  | 2026-12-02 | `estimate` de las 12 combinaciones en `s2_tuning_s2026_n225.json` (780 turnos): coste estimado total ≈ 3,1 USD, cota superior ≈ 10,4 USD; límites aprobados por la autora (USD): n20 0,50/0,50/1,00/1,00, n50 0,75/0,50/1,50/1,00, n100 1,00/0,75/2,00/1,25 (A0/C-min/A-min/A-min-estado) | 0 |
| T027  | 2026-12-02 | Humo en n100 con `s2_tuning_s2026_n3.json` (13 turnos), límite 0,10 USD: `20261202-161525_A-min_train_s2026` (118547 *tokens* de entrada, 1 error de ejecución) y `20261202-161552_A-min-estado_train_s2026` (33353); `schema_size` en cada turno (100 tablas en A-min, subesquema en A-min-estado), nivel y huella en `run.json`, procedencia del estado 13/13 | 0,015596 USD |
| T028  | 2026-12-02 | 12 ejecuciones completas (780 turnos cada una), dentro de sus límites. n20: A0 `20261202-214019` 0,1350, C-min `20261202-181554` 0,0802, A-min `20261202-170319` 0,1481, A-min-estado `20261202-215402` 0,0872; n50: A0 `20261202-161655` 0,3126, C-min `20261202-163026` 0,1378, A-min `20261202-164325` 0,3392, A-min-estado `20261202-211612` 0,1459; n100: A0 `20261202-171828` 0,6273, C-min `20261202-173459` 0,2396, A-min `20261202-175141` 0,6932, A-min-estado `20261202-175417` 0,2479 (USD). Cortes por `ConnectError` y por el tope mensual del proyecto (elevado por la autora) reanudados con `--run-id`; tres ejecuciones canceladas antes del primer turno (0 USD) se repitieron desde cero | 3,1940 USD |
| T029  | 2026-12-02 | `scale-report` en n20, n50 y n100 (R11) | 0 |
| T030  | 2026-12-02 | Decisión de la autora: se mantienen los candidatos léxicos de C-min (G1(b) ≥ 95 % en n20, n50 y n100); T031 no aplica; `config/estado.toml` sin cambios | 0 |
| T034  | 2026-12-02 | `power --metric token-ratio-ex` con el ajuste en n100 (razón 0,3470, SE 0,0051; ΔEX +1,26 pp, SE 1,623; 225 diálogos); capacidad restante 829: potencia 0,520 (n = 225), 0,764 (400), 0,850 (500), 0,971 (829); con diferencia verdadera 0: 0,451 (500), 0,657 (829). n mínimo con ≥ 80 %: 500 (`resultados/compuerta/potencia_s4.json`) | 0 |
| T037  | 2026-12-02 | Muestra `s4_confirmation_s2026_n829.json` (829 diálogos, 2503 turnos); `check-gold --level n100` 99,6 % (2494/2503) igual que en la base original: 9 turnos en 7 diálogos declarados en el registro previo (desviación del 100 % de la tarea) | 0 |
| T038  | 2026-12-02/03 | `estimate` (A-min 2,0166, A-min-estado 0,8086 USD) y `run --prereg` en n100: A-min `20261202-230656_A-min_train_s2026` 2,1781 USD (límite 4,00) y A-min-estado `20261203-013051_A-min-estado_train_s2026` 0,8711 USD (límite 1,75), 2503 turnos cada una. Cortes por `ConnectError` y por el saldo prepagado agotado (recargado por la autora) reanudados con `--run-id` | 3,0492 USD |
| T039  | 2026-12-03 | `efficiency-gate`: no superada por la no inferioridad (límite inferior de ΔEX −3,28 pp); razón 0,3886 [0,3826; 0,3953], G1(b) 95,09 %, procedencia 100 % (R12) | 0 |
| —     | 2026-12-03 | Análisis posterior a T039 (sin veredicto): `loss-analysis` sobre las dos ejecuciones de confirmación (R12) | 0 |
| T053  | 2026-12-03 | Muestra `s2_rescue_s2026_n815.json` (815 diálogos, 2659 turnos); `check-gold` 99,5 % (2645/2659) en la raíz de rescate y en la original (mismos 14 turnos); `estimate` y límites en R13 | 0 |
| T054  | 2026-12-03 | Ejecuciones de A-min, A-min-estado y A-min-estado-esq en la raíz de rescate (R13) | 4,1367 USD |
| T055  | 2026-12-03 | `loss-analysis` de ambas variantes frente a A-min; resultado y lectura en R13 | 0 |
| T057  | 2026-12-03 | `A-min-estado-amp` en la muestra de ajuste n100 (R14), límite 0,50 USD | 0,2892 USD |
| T058  | 2026-12-03 | `loss-analysis` frente a A-min y a A-min-estado; resultado en R14 | 0 |
| T060  | 2026-12-03 | `recall-replay --embed` (E1, E2) en ajuste, confirmación y rescate (R15), límite 0,10 USD | ≤ 0,06 USD |
| T062  | 2026-12-03 | `A-min-estado-emb` en la muestra de ajuste n100 (R16), límite 0,50 USD | 0,3238 USD |
| T064  | 2026-12-04 | `A-min-estado-col` en la muestra de ajuste n100 (R18), límite 0,50 USD | 0,3343 USD |
| T065  | 2026-12-04 | `A-min-estado-col` en confirmación `20261204-002758` (1,1395 USD) y rescate `20261204-025520` (1,1219 USD), límite 1,50 USD cada una; cortes por `ConnectError` reanudados con `--run-id`; lectura de R19 | 2,2614 USD |
| T066  | 2026-12-04 | Preparación de R20 (raíz n100 de *dev*, muestras, `estimate` de A-min) y decisión de no confirmar en S4; los `estimate` de A-min-estado-col calcularon *embeddings* sin aprobación previa (≈ 750 textos) | ≤ 0,02 USD |
| T067  | 2026-12-04/06 | Gate R21 en CoSQL n100 (900 diálogos, 3087 turnos): A-min `20261204-141158` 2,7921 USD (límite 4,00) y A-min-estado-col `20261206-173146` 1,4541 USD (límite 2,00); cortes por `ConnectError` y por el cierre de la sesión reanudados con `--run-id`; superado (R21) | 4,2462 USD |
| T068  | 2026-12-07 | Análisis posterior de R21 (`loss-analysis`, `sobreherencia.py`) y decisión R22 | 0 |
| T043  | 2026-12-07 | EHR-SeqSQL (R23): `estimate` (A-min 0,1240, A-min-estado-col 0,1207 USD) y `run --data-root`: A-min `20261207-042002` 0,1701 USD y A-min-estado-col `20261207-043902` 0,1964 USD (límite 0,22 cada una), 535 turnos; *embeddings* dentro de la cota de 0,05 USD | 0,3665 USD |
