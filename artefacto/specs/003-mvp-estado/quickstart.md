# Quickstart: validación de S2 (`003-mvp-estado`)

Desde `artefacto/`. Las ejecuciones con modelo real requieren `GEMINI_API_KEY` en `../.env` y un límite en USD fijado
por la autora. Órdenes en [contracts/cli.md](contracts/cli.md).

## 1. Sin modelo (siempre)

```bash
uv run pytest                                   # unitarias e integración, modelo simulado
uv run arnes parser-check --split train         # SC-002: ≥ 99 % de referencias analizadas
uv run arnes groups --seed 2026                 # grupos disjuntos de bases
uv run arnes sample --split train --group tuning --n 60 --seed 2026
uv run arnes gate --g1-only --sample resultados/muestras/<muestra_de_ajuste>.json   # G1(a) = 100 %
```

Resultado esperado: pruebas en verde; analizador ≥ 99 %; grupos y muestra idénticos al repetir; G1(a) = 100 %.

## 2. Con modelo simulado, de extremo a extremo

```bash
for c in A0 B1-min B2-min C-min; do uv run arnes run --config $c --sample <muestra> --model simulado --budget-usd 1 --yes; done
uv run arnes gate --runs <A0> <B1-min> <B2-min> <C-min>
```

Resultado esperado: cuatro ejecuciones completas, `details` con bloque, estado, traza y subesquema; informe de la
compuerta con G1–G4 calculados (las cifras no significan nada con el modelo simulado). Interrumpir una ejecución de
B2-min a mitad de un diálogo y reanudarla da el mismo estado (FR-021).

## 3. Ajuste (modelo real, muestra de ajuste)

Por cada iteración: anotarla en «Registro de ajuste» de [research.md](research.md) y versionarla; `arnes estimate`;
`arnes run` con el límite de la autora; `arnes tuning-criterion`; anotar resultado y decisión.

## 4. Registro previo y confirmación

1. `arnes power` con A0 y C-min del ajuste congelado → n; `arnes sample --group confirmation --n <n>`.
2. Redactar `preregistro.md`; commit propio con `config/estado.toml`, el *script* y la muestra.
3. `arnes run --prereg specs/003-mvp-estado/preregistro.md` para las cuatro configuraciones con cada modelo.
4. `arnes gate --runs … --robustness …` → `resultados/compuerta/<id>/informe.json`; veredicto.

## 5. Cierre

`make cifras-s2` genera `latex/tesis/cifras_s2.tex`; `make tesis` compila §4.3 con las macros.

## Resultado de la validación (T057, 2026-12-02; sin gasto)

| Escenario | Resultado |
|-----------|-----------|
| 1. Sin modelo | `pytest`: 472 pruebas superadas (37 e2e excluidas). Analizador 9012/9025 (99,86 %). Grupos 16/75/49 bases, idénticos. Muestra de ajuste «idéntica» (60 diálogos, 10 bases, 242 turnos). G1(a) 100 % (667/667), recuerdo 179/182, dependencia 18/669 |
| 2. Simulado | Cuatro ejecuciones completas (242 turnos cada una) con `details` (`state`, `state_block`, `trace`, `restricted`, `prev_parse_status`); `arnes gate --out` con G1–G4 calculados, procedencia 100 % (484/484) y aviso de ejecuciones sin registro previo. B2-min detenida por límite en el turno 8 (turno 3 del 2.º diálogo) y reanudada: SQL, estado, bloque y traza idénticos a la ejecución sin interrupción en 242/242 turnos (FR-021) |

Notas: `arnes gate --g1-only` sobrescribe `resultados/compuerta/g1_<grupo>.json` con los parámetros vigentes; el informe
versionado de la iteración 0 (huella `1f0233de…`) se restauró desde git (mismas cifras). Las ejecuciones simuladas y el
informe de la compuerta se escribieron fuera de `resultados/` o se borraron después. Al reanudar desde un *script* sin
terminal conviene redirigir la entrada (`< /dev/null`): una reanudación sin ella quedó esperando.
