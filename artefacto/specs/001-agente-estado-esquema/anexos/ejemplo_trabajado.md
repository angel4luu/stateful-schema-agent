# Anexo 3 — Ejemplo trabajado

Anexo de `../spec.md`. Diálogo **ilustrativo** (no procede de un *benchmark*; inventado para explicar el
funcionamiento) sobre una base universitaria con las tablas `student`, `advisor`, `course` y `enrollment`. Se usa
k = 2 y θ = 2 (valores iniciales del piloto). Muestra qué recibe cada configuración (A, B1, B2, C) y cómo evoluciona el estado de B2 y C.

## Diálogo base

| Turno | Pregunta | SQL predicho |
|---|---|---|
| t1 | «Nombres de los estudiantes de Informática» | `SELECT name FROM student WHERE dept = 'CS'` |
| t2 | «¿Cuáles tienen más de 20 años?» | `SELECT name FROM student WHERE dept = 'CS' AND age > 20` |
| t3 | «Muestra sus asesores» | `SELECT s.name, a.name FROM student s JOIN advisor a ON s.advisor_id = a.id WHERE s.dept = 'CS' AND s.age > 20` |

## Estado de B2 y C tras cada turno

| Tras | Tablas (origen, edad) | Columnas con rol | Valores de filtro | Uniones |
|---|---|---|---|---|
| t1 | student (t1, 0) | name [selección]; dept [filtro] | dept = 'CS' | — |
| t2 | student (t1, 0) | name [selección]; dept [filtro]; age [filtro] (t2) | dept = 'CS'; age > 20 (t2) | — |
| t3 | student (t1, 0); advisor (t3, 0) | + a.name [selección] (t3) | dept = 'CS'; age > 20 | student.advisor_id → advisor.id (t3) |

En el mismo punto, B1 solo contiene los elementos de SQL_t-1 (tablas, columnas con rol, valores y uniones), sin memoria
de turnos anteriores, y A no tiene nada explícito.

## Caso 1 — cambio de tema en t4

t4: «¿Cuántos cursos hay?» → SQL esperado: `SELECT count(*) FROM course`.

| | Durante t4 (antes de producir el SQL) | Después de t4 |
|---|---|---|
| **A** | El *prompt* contiene las preguntas t3 y t4, SQL_t3 (student, advisor, filtros) y el esquema completo. El LLM debe advertir que el tema es nuevo y no arrastrar los filtros; no hay ninguna señal explícita | Nada que limpiar |
| **B1** | El paso 1 marca student, advisor, sus columnas, los filtros y la unión de SQL_t3 como «del turno anterior»: señal **engañosa** que el vinculador debe ignorar. La edición recibe el esquema completo | En t5 se recalcula desde SQL_t4 (course): el ruido dura un turno |
| **B2** | El estado aún muestra student y advisor como activos (edad 0): **el mismo riesgo que B1**, porque el estado no puede detectar el cambio antes de que exista el SQL. La edición recibe el esquema completo | SQL_t4 no comparte tablas con el estado → **reinicio**: se retira todo salvo `course` |
| **C** | Como B2, y además la edición recibe el subesquema restringido. **Riesgo propio:** si ni el vinculador ni los candidatos por *embeddings* incluyen `course`, la restricción (paso 4) lo oculta al editor y C falla donde B2 acertaría; los candidatos por *embeddings* (decisión D7) reducen ese riesgo, porque `course` es la tabla más afín a la pregunta | Igual que B2: en t5 el estado está limpio |

## Caso 2 — filtro perdido por error en t3

Variante: SQL_t3 omite por error `s.dept = 'CS'`. t4: «¿Y sus correos?» (siguen siendo estudiantes de Informática).

| | Qué hay disponible en t4 | ¿Puede recuperar el filtro? |
|---|---|---|
| **A** | SQL_t3 (sin el filtro) como base de edición; con k = 2, las preguntas son t3 y t4: «Informática» estaba en t1, fuera de la ventana | **No**: el error se propaga |
| **B1** | Marca los elementos de SQL_t3, con sus valores; `dept = 'CS'` no está | **No**: B1 solo conoce SQL_t3 |
| **B2 y C** | El estado conserva `dept [filtro] = 'CS'` con edad 1 (no aparece en SQL_t3, pero 1 ≤ θ = 2) y se lo muestra al vinculador como elemento envejecido; en C, la edición lo recibe además en el subesquema | **Posiblemente**: el vinculador puede reincorporarlo; no está garantizado (lo decide el LLM) |

**Contrapartida.** Si el usuario hubiera retirado el filtro a propósito («ahora todos los estudiantes»), B2 y C seguirían
ofreciéndolo durante θ turnos y el vinculador tendría que descartarlo. θ equilibra recuperar omisiones frente a
arrastrar contexto obsoleto; por eso se ajusta en el piloto (FR-019).

## Qué ilustra

- La diferencia entre B1 y B2 es solo la **memoria de varios turnos** (caso 2): ambos tienen los mismos campos,
  incluidos los valores. Es la base de H1b.
- La diferencia entre B2 y C es la restricción de la edición: acota el contexto (H3), pero introduce un riesgo propio
  cuando la vinculación falla (caso 1), recogido en los casos límite de la especificación. Es la base de H1c.
- El reinicio actúa **después** del turno que cambia de tema, no antes.
