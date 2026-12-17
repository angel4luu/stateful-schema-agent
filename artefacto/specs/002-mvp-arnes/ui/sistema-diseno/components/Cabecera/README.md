# Cabecera

Cabecera centrada: marca con logo provisional y navegación repartida con puntos; la página actual va subrayada en malva.

- Una sola por pantalla, siempre arriba.
- Marca la página actual con `aria-current="page"`; no uses color de fondo.
- El logo es un círculo discontinuo en `accent` hasta que exista el definitivo.
- Jinja: `{% include "componentes/cabecera.html" %}` con la variable `actual`.
