# Specification Quality Checklist: Prueba de concepto del estado explícito del esquema, con compuerta

**Purpose**: Validar la completitud y la calidad de la especificación antes de `speckit-clarify` y `speckit-plan`
**Created**: 2026-12-01
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain — los 3 (FR-008, FR-014, SC-009) se resolvieron en `speckit-clarify`
  (2026-12-01)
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

## Traceability (constitución, principio II)

- [x] Cada FR lleva su tipo (Innovador, Ingeniería, Diseño de evaluación o mixto con partes declaradas)
- [x] Cada configuración remite a su análogo de 001 (tabla «Trazabilidad con la especificación 001»)
- [x] Ninguna afirmación de eficacia (FR-019, principio IV)

## Notes

- Se nombran algunos archivos del repositorio (`research.md`, `train.json`, `config/precios.toml`) y el modelo de S1
  como contexto heredado, igual que en 002; no fijan la implementación. La elección del analizador SQL queda para
  `speckit-plan` (FR-007).
- Resuelto en `speckit-clarify` (2026-12-01): FR-008, FR-014, SC-009 y el umbral de G1(a) (SC-006).

## Estado de cumplimiento al cierre (T058, 2026-12-02)

Pruebas: `uv run pytest` (472 superadas, T057). Ejecuciones e informes en `resultados/`; registro en `research.md`.

| Requisito       | Estado | Evidencia                                                                                                   |
|-----------------|--------|-------------------------------------------------------------------------------------------------------------|
| FR-001          | ✅     | `configs/a0.py`, `tests/unit/test_config_a0.py`; huella de `a0.txt` en el registro previo                   |
| FR-002, FR-003  | ✅     | `configs/stateful.py`, `tests/unit/test_config_stateful.py`, `test_render.py`; D1 (mismo bloque)            |
| FR-004          | ✅     | `context/views.py`, `context/candidates.py`, `tests/unit/test_schema_views.py`, `test_candidates.py`        |
| FR-005          | ✅     | Mismo modelo, decodificación y muestra en las 4 ejecuciones (`resumen.json`); la compuerta lo comprueba     |
| FR-006, SC-001  | ✅     | `state/`, `tests/unit/test_state.py` (reproducibilidad de estado y traza)                                    |
| FR-007, SC-002  | ✅     | `resultados/compuerta/analizador_train.json`: 9012/9025 (99,86 %)                                           |
| FR-008          | ✅     | `tests/unit/test_config_stateful.py`; recuentos separados en `resumen.json`                                 |
| FR-009          | ✅     | Módulos `state/` y `context/` reutilizados sin cambios por A-min + estado en 004                            |
| FR-010          | ✅     | `resultados/muestras/s2_grupos_s2026.json` (16/75/49 bases), `tests/unit/test_groups.py`                    |
| FR-011, SC-005  | ✅     | Estimación antes de cada ejecución; gasto 0,1188 (límite 0,50), 0,4184 (1,00) y 1,0888 USD (2,00)          |
| FR-012, FR-013  | ✅     | `resultados/ajuste/iteraciones.json` (0, B1, C0), `tests/unit/test_tuning_criterion.py`; C1 omitida (autora) |
| FR-014, SC-004  | ✅     | `preregistro.md` en el commit `6ba03ec`, anterior a la confirmación (`9f813c9`); iteración B1 en `4c44dc3`   |
| FR-015          | ✅     | Rescate no usado: decisión de la autora tras la estimación de 004 (T051)                                    |
| FR-016, SC-011  | ✅     | Robustez con `gemini-3.1-flash-lite` en el informe de la compuerta; coste total del sprint en §4.3          |
| FR-017          | ✅     | `gate/`, `tests/unit/test_gate.py`, `test_stats.py`; informe reproducido idéntico desde los registros (T056) |
| FR-018, SC-003  | ✅     | Historial predicho; procedencia 100 % (2986/2986) con ambos modelos                                         |
| FR-019          | ✅     | §4.3 como validación de concepto en *train*, sin SParC dev                                                  |
| FR-020          | ✅     | `tests/unit/test_catalogue.py`, `tests/integration/test_ui_routes.py`                                       |
| FR-021          | ✅     | `tests/integration/test_run_stateful.py`; reanudación a mitad de diálogo idéntica en 242/242 turnos (T057)  |
| FR-022          | ✅     | `details` por turno (`state`, `state_block`, `trace`, `restricted`)                                         |
| FR-023, SC-012  | ✅     | §4.3 con macros de `latex/tesis/cifras_s2.tex` (`make cifras-s2`), generadas del informe de la compuerta    |
| SC-006 (G1)     | ✅     | G1(a) 100 % (3714); G1(b) 99,47 % (1116/1122)                                                               |
| SC-007 (G2)     | ❌     | +2,04 pp [−0,27; +4,31]: la compuerta falla por G2 (declarado en §4.3)                                      |
| SC-008 (G3)     | ✅     | IM +4,95 pp; grupos +1,65 / +1,65 / +2,74 pp                                                                |
| SC-009 (G4)     | ✅     | +3,25 % frente a A0, por debajo de B2-min                                                                   |
| SC-010          | ✅     | Secundarios con QM, IM y EX en el informe de la compuerta                                                   |
