# Decisión tras el ajuste de 006 (T031)

**Fecha:** 2026-12-09. **Decisión de la autora:** cerrar la iteración MVP-4 como resultado negativo, sin ejecutar la
compuerta.

## Hechos (de `informe.json` y `potencia.json`, generados por `arnes inherit-report` e `inherit-power`)

- La ΔEX en t ≥ 2 de Ag+E2 con el módulo es negativa en las tres variantes, con el límite superior del IC 95 % por
  debajo de 0 en todas (`pairs.*.delta_ex`).
- La proporción de turnos t ≥ 2 con errores de herencia apenas cambia con el módulo
  (`metrics.*.heritage_union_pct`).
- Con la capacidad completa de la compuerta, la diferencia mínima detectable supera el margen de 2 pp
  (`potencia.json`: `feasible = false`, `recomendacion = "decision_autora"`).

## Regla aplicada

research.md, R8 (ajuste sin efecto): si la ΔEX de Ag+E2 es ≤ 0 con todas las variantes, la autora decide entre la
compuerta con n = 1018 o el cierre como negativa sin gastar la compuerta. Se elige el cierre: la compuerta solo podría
confirmar un perjuicio que el ajuste ya muestra.

## Alcance y limitaciones

- El ajuste es exploratorio (FR-010); no hay veredicto con registro previo. El resultado se informa como negativo
  exploratorio, sin segunda ronda.
- Las ejecuciones sin módulo son las de 005 (R7), con el mismo modelo, muestra y raíz (misma huella de `tables.json`);
  las ejecuciones con módulo son de 2026-12-08/09.
- Ag + módulo no se ejecutó: ninguna variante mejoró Ag+E2 (FR-006 elige la variante solo para continuar).
- Consecuencia: el módulo no entra en Ag\* ni en Ag\*+E (S5). La siguiente iteración es S4c (`007-valores-ejemplos`).
