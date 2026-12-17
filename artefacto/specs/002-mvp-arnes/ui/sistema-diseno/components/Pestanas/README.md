# Pestanas

Selector de configuración como pestañas de texto centradas; la activa en malva subrayada, las no construidas deshabilitadas con su sprint.

- Opciones: Todas, P, R, A, B1, B2, C, en este orden.
- Una configuración sin construir lleva `disabled` y `title="Disponible en el sprint S3"`.
- Con HTMX: `hx-get="/?config=P"` sobre la lista de ejecuciones; el servidor marca `aria-selected`.
