# Margen de no inferioridad: búsqueda y consecuencias (2026-12-03)

Nota de trabajo posterior a la compuerta (R12). Búsqueda exploratoria, no sistemática; sin gasto de API.

## Qué se encontró

- No se halló una convención ni una guía específica en NLP o *text-to-SQL* para fijar el margen de no inferioridad.
- Fuera del área, el margen se fija antes de ver los datos y se justifica por criterio práctico y estadístico: extensión
  CONSORT para ensayos de no inferioridad (Piaggio et al., 2012, DOI 10.1001/jama.2012.87802; DOI comprobado en
  OpenAlex) y guía de la EMA sobre la elección del margen (EMEA/CPMP/EWP/2158/99, hoy en sustitución por un borrador).
- Potencia en NLP: Card et al. (EMNLP 2020, DOI 10.18653/v1/2020.emnlp-main.745; DBLP) documentan que los
  experimentos con poca potencia son habituales.
- Subesquemas en esquemas grandes: Luoma y Kumar (PVLDB 19(9), 2026, DOI 10.14778/3819518.3819531; DOI tomado del PDF)
  informan que la mayoría de los métodos pierde entre 3 y 10 % de exactitud de ejecución en esquemas pequeños y que, en
  esquemas grandes, algunos reducen *tokens* manteniéndola en general. Es una pérdida observada, no un margen aceptable.
- Hay preprints recientes de un solo autor o sin resultados que usan 2 o 3 puntos; no sirven como convención.

## Potencia aproximada con diálogos de dev y no usados (1570 turnos t ≥ 2)

Calculada desde la cifra previa (84 % a 3 pp con diferencia verdadera 0); aproximación normal, IC 95 %.

| Diferencia verdadera | Margen 2 pp | Margen 3 pp |
|---|---|---|
| 0 pp | 50 % | 84 % |
| −0,5 pp | 31 % | 69 % |
| −1,3 pp (la observada en la confirmación) | 10 % | 39 % |

## Consecuencia

Pasar de 2 a 3 pp después de ver el resultado no tiene respaldo en la literatura y, si la diferencia verdadera es la
observada, tampoco daría un veredicto probable. Recomendación: conservar el margen de 2 pp como se fijó (compuerta no
superada), no declarar un margen nuevo y medir en dev la relación entre *tokens* y exactitud con su intervalo,
registrada antes de ejecutar y con la baja potencia declarada. Decide la autora (con su asesor).
