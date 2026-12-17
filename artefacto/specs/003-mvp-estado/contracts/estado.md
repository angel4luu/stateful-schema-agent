# Contrato: paquetes `state/` y `context/` (FR-009, R14)

Clases deterministas, sin LLM y sin acceso al SQL de referencia salvo en la evaluación fuera de línea (`gate/`), que usa
las mismas clases con otra entrada. Los objetos de valor son inmutables (`@dataclass(frozen=True, slots=True)`); ningún
método modifica su receptor ni sus argumentos. S4 las reutiliza sin cambios y las expone como herramientas del agente
(001/FR-006). Tipos y campos en [data-model.md](../data-model.md).

## Esquema (`data/schema.py`)

```text
DbSchema                                   # objeto de valor; get_schema(db_id) -> DbSchema (conserva .ddl de S1)
  db_id, ddl, tables, columns, foreign_keys
  neighbours(tables: frozenset[str], depth: int) -> frozenset[str]
  ddl_for(tables: Iterable[str], first: Sequence[str] = (), mark: str | None = None) -> str
```

## Estado (`state/`)

```text
SqlElementExtractor(schema: DbSchema)
  extract(sql: str) -> Elements             # R1–R2; nunca lanza: fallo → Elements.parse_status = UNPARSEABLE

SchemaState                                 # objeto de valor
  empty() -> SchemaState                    # @classmethod
  apply(elements: Elements, turn: int, theta: int) -> tuple[SchemaState, Trace]   # R3
  active_tables -> frozenset[str]
  to_dict() -> dict

StateTracker(extractor: SqlElementExtractor, theta: int)
  replay(history: Sequence[str]) -> StateTimeline   # estados y trazas tras SQL_1..SQL_{t-1}

StateRenderer(params: StateParams)
  render(view: ElementView, with_memory: bool) -> str   # R4; vacío si no hay elementos
```

## Contexto del esquema (`context/`)

```text
class CandidateSource(Protocol):
  candidates(question: str, schema: DbSchema, k: int) -> list[tuple[str, int]]
LexicalCandidates()                         # R5; S4 añade EmbeddingCandidates con el mismo protocolo

class SchemaView(Protocol):
  build(schema: DbSchema, active_tables: frozenset[str], question: str) -> SchemaContext
FullSchemaView()                            # A0
ActiveFirstSchemaView()                     # B1-min, B2-min: tablas activas primero y marcadas
RestrictedSchemaView(candidates: CandidateSource, depth: int, k: int, fallback: Fallback)   # C-min (R5)
```

`SchemaContext` = DDL que recibe el modelo + `RestrictedSchema` (tablas con su `TableOrigin`, `full_schema`).

## Vistas de elementos (`configs/stateful.py`)

```text
class ElementView(Protocol):
  view(history: Sequence[str]) -> ElementSnapshot     # elementos a mostrar + estado/traza para `details`
CarryOverView(extractor)                    # B1-min: solo SQL_{t-1}
MemoryView(tracker: StateTracker)           # B2-min, C-min
```

**Garantías:** misma entrada → misma salida (SC-001), comprobada serializando dos veces; conjuntos ordenados al
serializar; ninguna clase lee archivos salvo `get_schema`, que construye `DbSchema` una vez por base desde la base
SQLite de solo lectura (con las claves foráneas de `tables.json` si faltan, como R8 de 002).
