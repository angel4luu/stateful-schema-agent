# Contrato: paquete `fewshot/` y configuraciones (007)

## Tipos (`types.py`)

- `FewshotVariant`: `V1` (k = 3, pregunta), `V2` (k = 6, pregunta), `V3` (k = 3, pregunta anterior | pregunta).
- `BankItem`, `Retrieval`, `ValueFix`: ver [data-model.md](../data-model.md). Todos con `to_dict()` serializable.

## Banco y recuperación

```python
ExampleBank.load(exclude_samples: Sequence[Path], root: Path | None = None) -> ExampleBank
ExampleBank.sha256 -> str
ExampleRetriever(bank: ExampleBank, embedder: Embedder, variant: FewshotVariant)
ExampleRetriever.retrieve(ti: TurnInput) -> Retrieval   # nunca la base de ti; nunca llama al modelo de generación
ExampleRetriever.texts() -> list[str]                    # textos del banco para fewshot-bank
```

## Bloque

```python
render_block(retrieval: Retrieval, header: str) -> str        # "" si no hay ejemplos
insert_block(prompt: str, block: str) -> str                  # antes de "Current question: "; ValueError si el anclaje no es único
```

## Búsqueda de valores

```python
ValueFixer(db_file: Path, schema: DbSchema, timeout_s: float = TIMEOUT_S)
ValueFixer.fix(sql: str) -> tuple[str, list[ValueFix]]        # no lanza; SQL sin cambios si no se analiza
```

## Envoltorio y configuraciones

```python
FewshotWrapper(inner: SingleCallConfig, client: LLMClient, retriever: ExampleRetriever,
               fixer_for: Callable[[str], ValueFixer] | None)   # cumple SingleCallConfig
```

- `answer` devuelve `ConfigOutput` con `details.fewshot = {variant, k, bank_sha256, retrieval, value_fixes,
  latency_ms}`; en Ag+E2 se conservan los detalles del estado.
- Registradas (`sprint = "S4c"`): `A-min-ej{1,2,3}`, `A-min-estado-col-ej{1,2,3}` y las mismas con sufijo `v`.
- Sin componente activo (bloque vacío y sin `fixer`), el *prompt* es idéntico al de A-min / A-min-estado-col (SC-002).
