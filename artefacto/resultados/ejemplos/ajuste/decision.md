# Decisión tras el ajuste de 007 (T033)

**Fecha:** 2026-12-09. **Decisiones de la autora:**

1. cerrar la iteración MVP-5 como resultado negativo, sin ejecutar la compuerta;
2. dar por terminada la fase de MVP (S4–S4c), sin más iteraciones sobre lo construido;
3. fijar la configuración de partida de S5 que se indica abajo.

## Hechos del ajuste (de `informe.json` y `potencia.json`, generados por `arnes fewshot-report` y `fewshot-power`)

- La ΔEX en t ≥ 2 de Ag+E2 con ejemplos es negativa en las tres variantes (`pairs.*.delta_ex`); en V2 el límite
  superior del IC 95 % queda por debajo de 0.
- La proporción de turnos t ≥ 2 con error de selección no baja con ninguna variante (`metrics.*`).
- Con la capacidad completa de la compuerta (1018 diálogos), la diferencia mínima detectable supera el margen de 2 pp
  (`potencia.json`: `feasible = false`, `recomendacion = "decision_autora"`).
- La búsqueda de valores no se midió durante la ejecución (`sin_medir`): ninguna variante mejoró Ag+E2 (R9).

## Regla aplicada

research.md, R9 (igual que R8 de 006): con ΔEX ≤ 0 en todas las variantes, la autora decide entre la compuerta con
n = 1018 o el cierre como negativa. Se elige el cierre: la compuerta solo podría confirmar un perjuicio que el ajuste ya
muestra.

## Análisis de cierre (sin llamadas al modelo; `resultados/exploracion/cierre_mvp/`)

Cada análisis se hizo dos veces, por separado: Claude (`claude/`) y Codex (`codex/` e informes
`specs/007-valores-ejemplos/codex_cierre_{A,B,C,D,E}_informe.md`). Los dos coinciden en todas las cifras
compartidas; las diferencias de convención se anotan en cada informe.

| Análisis | Pregunta | Resultado de ambos |
|---|---|---|
| A, mapa | ¿Arregla alguna variante de MVP-4 o MVP-5 su categoría objetivo sin romper más de lo que arregla? | No (criterio A1 falso en las seis); las pérdidas se repiten entre variantes hermanas |
| B, políticas | ¿Recupera alguna regla de selección o de voto, validada fuera de muestra, ≥ 2 pp? | No (B1 y B2 falsos) |
| C, valores | ¿La búsqueda de valores exacta perjudica? | No: sin pérdidas en SParC y ganancia en CoSQL R21 (C1 y C2 ciertos) |
| D, S5 | Respaldo por cero filas, historial acotado, vinculación | Quitar el respaldo pierde EX en ambas muestras; el historial acotado tiene más riesgo que ganancia acotada; la vinculación tiene margen y el subesquema casi siempre contiene las tablas del oro |
| E, arreglos | ¿Qué arreglo, y con qué confianza? | Búsqueda de valores con contención y similitud (V3): confianza media; cambios del respaldo (R1, R3): baja |

Determinismo: la decodificación usa temperatura 0; las ejecuciones repetidas dan el mismo SQL, así que las diferencias
no son ruido de muestreo.

## Configuración de partida de S5 (Ag\* y Ag\*+E)

| Elemento | Decisión | Confianza | Base |
|---|---|---|---|
| Restricciones heredadas (MVP-4) | Fuera | Alta | Ajuste de 006 y análisis A y B |
| Ejemplos en la entrada (MVP-5) | Fuera | Alta | Ajuste de 007 y análisis A y B |
| Búsqueda de valores V3 (exacta; si no, contención; si no, similitud ≥ 0,85), umbrales congelados | Dentro | Media | Análisis C y E |
| Respaldo a esquema completo ante cero filas o error | Dentro, sin cambios | Alta frente a quitarlo | Análisis D y E |
| Vinculación explícita | Se prueba con la comprobación de no perjuicio | Desconocida | Análisis D |
| Historial acotado | Última prioridad; no se descarta | Media | Análisis D (cotas y riesgo como aproximaciones) |

Condiciones para S5:

- la búsqueda de valores se aplica en un único punto del flujo, que se fija en el diseño de S5 (hoy se aplica también a
  la corrección después de elegirla);
- una comprobación conjunta de no perjuicio con ejecuciones nuevas, protocolo y umbrales congelados, y criterios de EX,
  pérdidas y coste;
- las cotas y los techos con oro no se informan como ganancias logradas.

## Alcance y limitaciones

- El ajuste es exploratorio (FR-010); no hay veredicto con registro previo. US3 no se ejecuta.
- Los análisis de cierre son posteriores a los datos y simulan sobre ejecuciones guardadas: los turnos siguientes
  conservan el historial original.
- La ganancia de la búsqueda de valores sale de CoSQL R21; en SParC afecta a un solo diálogo.
- CoSQL se publica solo como agregados. *dev* de SParC no se usa (reservado a S8).
- Gasto del ajuste: 1,13 USD (tres ejecuciones; `resumen.json` de cada una). Los análisis de cierre no gastan.
