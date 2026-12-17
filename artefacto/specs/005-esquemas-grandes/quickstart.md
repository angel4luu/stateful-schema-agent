# Quickstart: validación de 005 (esquemas grandes)

Desde `artefacto/`. Los pasos 1–3 no gastan; los pasos 4–6 llaman al modelo y exigen un límite en USD fijado por la
autora a partir de `arnes estimate`.

## Requisitos

- Copia local de SParC (como S1–S3) y `uv sync`.
- Clave de la API en `.env` (solo pasos 4–6).
- Para el paso 6, EHR-SeqSQL y `mimic_iii.sqlite` descargados en `datos_externos/ehrseqsql/` (R9).

## 1. Calidad

```bash
uv run ruff check . && uv run mypy && uv run pytest
```

Esperado: sin errores; las pruebas nuevas de `scale/` y `external/` pasan, y la regresión de R2 reproduce un turno de S3.

## 2. Bases ampliadas y comprobación (US1)

```bash
uv run arnes enlarge --level n20
uv run arnes enlarge --level n50
uv run arnes enlarge --level n100
uv run arnes check-gold --level n100 --sample resultados/muestras/s2_tuning_s2026_n225.json
```

Esperado: `comprobacion.json` con 0 diferencias en cada nivel; `check-gold` al 100 %; repetir `enlarge` da las mismas
huellas ([contracts/ampliacion.md](contracts/ampliacion.md)).

## 3. Ejecución simulada

```bash
uv run pytest tests/integration -k scale
```

La ejecución simulada se hace en las pruebas de integración (la CLI no expone el modelo simulado). Esperado: registros con `schema_size`, *tokens* por turno y procedencia del estado del 100 %.

## 4. Ajuste por nivel (US2)

`arnes estimate` y `arnes run` de A0, C-min, A-min y A-min-estado en cada nivel; después
`arnes scale-report --level <nivel> --runs …`. Esperado: informe con las medidas de FR-009, la razón de *tokens* y la
decisión de FR-010.

## 5. Registro previo y compuerta (US3)

`arnes power …` → `preregistro.md` en su propio commit → `arnes sample --group confirmation --exclude
resultados/muestras/s2_confirmation_s2026_n364.json …` → `arnes run --prereg …` (A-min y A-min-estado en n100) →
`arnes efficiency-gate …`. Esperado: informe con cada criterio y su resultado.

## 6. EHR-SeqSQL (US4, exploratorio)

`arnes ehrseqsql-import …` → `arnes run --data-root ../datos_externos/ehrseqsql/raiz …` (A-min y A-min-estado-col,
R23) → `resultados/ehrseqsql/agregado.py`. Esperado: solo `resultados/ehrseqsql/` con agregados y procedencia en
`git status`.

## 7. Cierre (US5)

```bash
make cifras-s4 && make tesis
```

Esperado: macros regeneradas sin cambios al repetir, y la tesis compila sin referencias indefinidas.

## Validación (T048, 2026-12-07, sin gasto)

| Paso | Resultado |
|------|-----------|
| 1    | `ruff check .` y `mypy` sin errores; `pytest` 598 pruebas superadas (37 e2e no seleccionadas) |
| 2    | `enlarge --check-only` en n20, n50 y n100: 0 diferencias en 5799 turnos, ficheros sin cambios; `check-gold --level n100` 100 % en QM, IM y EX |
| 3    | Incluido en el paso 1 (`tests/integration`) |
| 4–5  | `scale-report` de n100 y `efficiency-gate` regenerados desde los registros: mismas cifras; solo cambia la forma de escribir `root` cuando `--out` está fuera del repositorio |
| 6    | `git status` tras US4: solo agregados, procedencia y muestra (índices y número de turnos) |
| 7    | `make cifras-s4` dos veces: macros y figura idénticas; `make tesis` sin referencias indefinidas |
