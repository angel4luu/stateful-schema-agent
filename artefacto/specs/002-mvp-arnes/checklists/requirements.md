# Specification Quality Checklist: MVP — arnés de evaluación multiturno con la configuración P

**Purpose**: Validar que la especificación está completa y tiene calidad suficiente antes de planificar
**Created**: 2026-11-04
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- Iteración 1 de la validación (2026-11-04): todos los elementos pasan.
- Menciones de tecnología que se aceptan por ser parte del dominio, no de la implementación: SParC, SQL, SQLite (el
  formato de las bases del *benchmark*) y «modelo accesible por API» (restricción D-A1 de la constitución). El nombre
  del proveedor (Gemini) solo figura en los supuestos, porque la elección del modelo pertenece al plan.
- Cada requisito lleva su tipo (principio II) y la referencia a la especificación 001; las cifras de la RSL que los
  justifican están en 001.
- Pendiente para el plan: comprobar la licencia del procedimiento de evaluación oficial de SParC y resolver la
  discrepancia entre la constitución («un commit por fase») y `CLAUDE.md` (un commit por tarea en `artefacto/` durante
  el Hito 2), mediante una enmienda menor de la constitución.
- Iteración 2 (2026-11-25, tras añadir US4 por decisión de la autora): todos los elementos siguen pasando. «Interfaz web
  local» y «navegador» describen el uso, no la implementación; la tecnología (FastAPI, HTMX, Playwright) solo figura en
  el plan.

## Estado tras las pruebas (2026-12-01, T066)

Comprobado con `uv run pytest` (unitarias e integración) y `uv run pytest -m e2e` sin fallos, y con las ejecuciones
reales de T067 y T068. Resumen oficial: `resultados/20261130-155917_P_train_s2026/resumen.json` (P versión 2).

| Requisito | Estado                          | Evidencia                                                                                                       |
|-----------|---------------------------------|-----------------------------------------------------------------------------------------------------------------|
| FR-001    | Cumplido                        | `test_config_p.py`; P v2 en `resultados/20261130-155917_P_train_s2026/`                                         |
| FR-002    | Cumplido; se confirma en S2     | Interfaz `configs/base.py` (contracts/configuracion.md); se prueba al añadir R sin tocar `harness/`             |
| FR-003    | Cumplido                        | `test_data.py` (huella de la fuente); conexión de solo lectura en `harness/sql_exec.py` y `metrics/official.py` |
| FR-003b   | Cumplido                        | `test_data.py::test_ddl_has_primary_and_foreign_keys_and_no_rows`; R8: complemento en 0 bases (T061)            |
| FR-004    | Cumplido                        | `test_data.py`, `test_cli_sample.py`; `resultados/muestras/train_s2026_n20.json`                                |
| FR-005    | Cumplido                        | `test_turn_input.py`, `test_run_p.py::test_history_is_predicted_sql_never_gold`; escenario 10 (T068)            |
| FR-006    | Cumplido                        | `test_data.py` (límite de tiempo, escrituras rechazadas); `test_run_p.py` (el diálogo continúa)                 |
| FR-007    | Cumplido                        | `test_official_metrics.py` (adaptador = `evaluate()` oficial, `e97acc5`)                                        |
| FR-008    | Cumplido                        | `test_run_p.py::test_run_p_with_gold_answers_gives_summary_by_turn_group`; `by_turn_group` en el resumen        |
| FR-009    | Cumplido                        | `test_official_metrics.py`, `test_recompute.py`; escenarios 3 y 9 (T061)                                        |
| FR-010    | Cumplido                        | `test_cost.py`, `test_budget_resume.py`; confirmación y cancelación en `arnes run`; escenario 8 (T068)          |
| FR-011    | Cumplido                        | `test_run_metadata.py`; `run` en el resumen oficial                                                             |
| FR-012    | Cumplido                        | `test_run_metadata.py`; `decoding` en el resumen oficial                                                        |
| FR-013    | Cumplido                        | `test_budget_resume.py`, `test_retries.py`; escenario 7 (T068)                                                  |
| FR-014    | Cumplido                        | `test_no_secrets.py`; clave solo en `.env`; modelo por API sin entrenamiento (T036)                             |
| FR-015    | Cumplido                        | `git check-ignore runs/` (T065); `test_no_secrets.py` (sin rutas locales en `resultados/`)                      |
| FR-016    | Cumplido                        | `arnes ui` fija `host="127.0.0.1"`; la interfaz solo lee `runs/` y `resultados/`                                |
| FR-017    | Cumplido                        | `test_ui_routes.py` (pantallas, pestañas, 404); `e2e/test_review.py`                                            |
| FR-018    | Cumplido                        | `test_ui_routes.py` (límite, confirmación, bloqueo, 409, reanudación)                                           |
| FR-019    | Cumplido                        | `test_ui_routes.py::test_progress_partial_polls_while_running_and_refreshes_at_end`; `e2e/test_launch.py`       |
| FR-020    | Cumplido                        | `test_ui_routes.py::test_no_response_contains_the_key`, `test_no_secrets.py`                                    |
| FR-021    | Cumplido                        | `e2e/test_visual.py` (capturas aprobadas, T044); `e2e/test_accesibilidad.py` (WCAG AA, T064)                    |
| SC-001    | Cumplido                        | `test_turn_input.py`; escenario 10 con gasto real (T068)                                                        |
| SC-002    | Cumplido                        | Resumen oficial: QM, IM, EX y grupos de turno sobre los 20 diálogos (T067)                                      |
| SC-003    | Cumplido                        | `test_run_metadata.py`; `estimated_cost_usd` y `cost.per_turn` en el resumen oficial (T067)                     |
| SC-004    | Cumplido                        | `test_official_metrics.py::test_gold_as_predictions_scores_100`; escenario 3 (T061)                             |
| SC-005    | Cumplido                        | `test_recompute.py`, `test_cli_sample.py`; escenarios 2 y 9 (T061)                                              |
| SC-006    | Cumplido                        | `test_budget_resume.py`; `spent_usd` ≤ `budget_usd` (T067); escenario 8 (T068)                                  |
| SC-007    | Cumplido                        | Ejecución oficial con estado `completed` sin intervención (T067)                                                |
| SC-008    | Cumplido                        | `e2e/test_review.py`; escenario 11 con la ejecución real (T068)                                                 |
| SC-009    | Cumplido                        | `e2e/test_launch.py` (modelo simulado); escenario 12 con gasto real (T068)                                      |

- FR-002 queda pendiente de confirmación en S2: la interfaz común existe, pero solo se prueba de verdad al añadir una
  segunda configuración sin modificar `harness/`.
- FR-021 quedó cerrado con la revisión de accesibilidad (T064, 2026-12-01).
- Fuera de los FR y SC, pero declarado como limitación: las consultas que el analizador oficial de QM no procesa
  (`counts.qm_parse_failed` en el resumen) y la posible contaminación de SParC (`limitations`).
