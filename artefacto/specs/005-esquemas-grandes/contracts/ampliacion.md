# Contrato: raíz de datos por nivel y bases ampliadas

## Estructura de una raíz

```text
datos_externos/sparc_ampliado/<nivel>/      # nivel ∈ {n20, n50, n100}; ignorado por git
├── train.json  → enlace a la copia de SParC (sin cambios)
├── dev.json    → enlace a la copia de SParC (sin uso en S4)
├── tables.json                              # entradas de Spider ampliadas (índices coherentes)
└── database/<db_id>/<db_id>.sqlite          # base original + distracciones
```

Cada nivel se construye una sola vez para **todas** las bases de los grupos de ajuste y de confirmación (91), de modo
que la muestra de confirmación no obliga a reconstruir; las demás entradas de `tables.json` se copian sin cambios.

## Garantías

1. Las tablas originales, sus columnas, sus datos y sus claves foráneas son idénticos a los de SParC.
2. Cada distracción se llama `<db_origen>__<tabla>` (minúsculas), conserva columnas y tipos y solo tiene claves
   foráneas hacia distracciones de su misma base de origen incluidas en el nivel.
3. El nivel mayor contiene las distracciones del menor, en el mismo orden (`DistractorPlan.order`, semilla 2026).
4. `check-gold` sobre la raíz da 100 % y la comprobación de R4, sobre todos los diálogos de *train* de esas bases, da 0
   diferencias; si no, la construcción falla y no
   deja una raíz parcial.
5. Reconstruir con la misma semilla y la misma copia de SParC produce las mismas huellas (`manifiesto.json`).

## Uso por el arnés

`--level <nivel>` resuelve la raíz; el arnés la pasa a `get_schema`, a la ejecución, a la evaluación oficial, a C-min
(`schema_of`) y a `AgenticConfig` (`root`). `run.json` guarda `level` y `tables_sha256`; reanudar con otra raíz es un
error.
