# Procedencia

Copia sin modificar del código oficial de evaluación de Spider, SParC y CoSQL (research.md, R1).

| Campo | Valor |
|---|---|
| Repositorio | https://github.com/taoyds/test-suite-sql-eval |
| *Commit* | `e97acc546ecbee8fa27fa8dbf025ef61493a876c` (2022-08-03) |
| Fecha de copia | 2026-11-30 |
| Licencia | Apache-2.0 (`LICENSE`, copiado del repositorio) |
| Método | Descarga de cada archivo desde `raw.githubusercontent.com` en ese *commit* |

| Archivo | Líneas | SHA-256 |
|---|---|---|
| `evaluation.py` | 938 | `7401e4014a8955376a7919c06903a7f0ab403c99e89f94204cd8f4c8e32ae779` |
| `process_sql.py` | 566 | `927fc564f7a8e34f09f009a2f5564a83fdf95226440dde84c87871fd65fe55a1` |
| `exec_eval.py` | 245 | `29d034db28904490c28037537a14fbb0150b6e86cef0049076c0511d6b6b77f7` |
| `exec_subprocess.py` | 47 | `1366694f8ad4d80cdd8fb45eb8c34f48f101fa88c3e0792bd3519f6bbe8530d9` |
| `parse.py` | 224 | `ef04211a6e1c1e142571157f5c1999613e3451084c044083b2de1977f1f622c5` |
| `LICENSE` | 201 | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |

**Uso.** Los módulos se importan entre sí sin paquete (`from process_sql import ...`); el adaptador `src/schema_agent/metrics/official.py` añade esta carpeta a `sys.path`. `process_sql.py` usa `nltk.word_tokenize`, que requiere los datos `punkt` de NLTK. No se modifica ningún archivo: un cambio de versión exige una copia nueva y actualizar esta tabla.
