# Databricks (Free Edition): cómo se despliega y ejecuta

Workspace de Free Edition, catálogo `workspace`. Todo se maneja por API con un token personal (`DATABRICKS_HOST` y `DATABRICKS_TOKEN` en el entorno); no hay pasos manuales salvo generar el token una vez.

## Estructura

Volume `/Volumes/workspace/relaves_bronze/raw/`, reflejo de `data/` local:

| Carpeta | Contenido |
|---|---|
| `raw/` | Descargas crudas con `manifest.json` (catastro, cochilco) |
| `interim/` | `rivers_chile.parquet` (HydroSHEDS bloquea a Databricks con 403, se sube desde local), `usgs_events.parquet`, `features_geo.parquet` |
| `snapshot/` | Parquet final para API y app |
| `code/relaves_src.zip` | Paquete `relaves` y semillas, generado por `scripts/deploy_databricks.py` |

Schemas: `relaves_bronze`, `relaves_silver`, `relaves_gold`.

## Flujo

```bash
export DATABRICKS_HOST=https://<workspace>.cloud.databricks.com DATABRICKS_TOKEN=...
uv run python scripts/deploy_databricks.py          # zip de código al Volume + notebooks por API
uv run python scripts/run_databricks.py 06_load_bronze   # corre un notebook como job serverless
```

`bootstrap.py` (invocado con `%run ./bootstrap`) extrae el zip a un directorio temporal propio (un `/tmp` compartido entre tareas daba `PermissionError`) y lo agrega a `sys.path`.

## Decisiones aprendidas

- **No usar Git folders para importar código.** Desde jobs serverless, `/Workspace/...` falló con `Input/output error` en archivos distintos en cada ejecución. El código viaja como zip a un Volume, que sí funciona.
- **Entorno serverless versión 4** (Python 3.12, pandas 2.2, pyarrow 19). La versión 2 mezclaba pandas 3 con pyarrow y scikit-learn rotos. Las dependencias están en `requirements.txt` (sin PySpark).
- **Sesión de Spark:** `SparkSession.builder.getOrCreate()` en el notebook; el global `spark` falla si la primera celda del notebook es `%md`.
- **Resultados de un job:** terminar el notebook con `dbutils.notebook.exit(json)`; los `print` no se capturan.
