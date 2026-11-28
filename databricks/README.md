# Databricks (Free Edition): puesta en marcha

Pasos manuales, una sola vez. El workspace es el de Free Edition con catálogo `workspace`.

## 1. Schemas y Volume

En un notebook (o en el SQL Editor):

```sql
CREATE SCHEMA IF NOT EXISTS workspace.relaves_bronze;
CREATE SCHEMA IF NOT EXISTS workspace.relaves_silver;
CREATE SCHEMA IF NOT EXISTS workspace.relaves_gold;
CREATE VOLUME IF NOT EXISTS workspace.relaves_bronze.raw;
```

Estructura del Volume (`/Volumes/workspace/relaves_bronze/raw/`), reflejo de `data/` local:

| Carpeta | Contenido |
|---|---|
| `raw/` | Descargas crudas con `manifest.json` (catastro, worldpop, cochilco) |
| `interim/` | `rivers_chile.parquet` (subido a mano: HydroSHEDS bloquea a Databricks con 403), `usgs_events.parquet`, `features_geo.parquet` |
| `snapshot/` | Parquet final para API y app |

Subir `data/interim/rivers_chile.parquet` a `interim/` desde Catalog > Volumes > Upload.

## 2. Código del repo

Crear un Git folder (Workspace > Create > Git folder) apuntando al repo de GitHub. Los notebooks de `databricks/` ejecutan `%run ./bootstrap`, que agrega `src/` a `sys.path`. Si Git folders no estuviera disponible: `uv build` y subir el wheel a un Volume.

## 3. Dependencias

Panel **Environment** del notebook serverless: agregar el contenido de `requirements.txt` (no instalar PySpark). Alternativa: `%pip install -r requirements.txt` en la primera celda, seguida de `dbutils.library.restartPython()`.

## 4. Verificación

Ejecutar `00_smoke_test.py` desde el Git folder: todos los checks deben dar PASS (HydroSHEDS aparece con HTTP 403, esperado).
