# Runbook: activar y presentar el observatorio

Objetivo: dejar el producto arriba en pocos minutos, sin reconstruir nada. Todo se maneja con `make`.

## 0. Una sola vez (si no existe)

1. Workspace de Databricks Free Edition (catálogo `workspace`).
2. Token personal: *Settings > Developer > Access tokens > Generate new token*. El token puede vencer: si los comandos responden 401/403, generar uno nuevo.
3. Exportar en la terminal (no se guardan en el repo):

```bash
export DATABRICKS_HOST=https://<workspace>.cloud.databricks.com   # solo el dominio, sin /browse/... ni ?o=...
export DATABRICKS_TOKEN=<token>
```

4. `uv sync`.

## 1. Presentar (caso normal: el workspace ya tiene todo desplegado)

```bash
make dbx-status     # qué existe: apps, job, pipeline y snapshot en el Volume
make dbx-up         # enciende relaves-api y relaves-map si están apagadas
```

Abrir las URLs que imprime `dbx-up` **con sesión iniciada en el workspace**: las Apps no aceptan token, solo login OAuth. Las Apps se apagan solas a las 24 h; repetir `make dbx-up`.

Plan B sin Databricks (mismo mapa, snapshot versionado en `data/snapshot/`):

```bash
make demo-local     # http://localhost:8501
```

Capturas de respaldo: `docs/img/`.

## 2. Si `dbx-status` dice "NO EXISTE"

| Falta | Comando |
|---|---|
| Job, pipeline, notebooks, zip de código | `make dbx-deploy` (también redespliega las dos Apps) |
| Snapshot en el Volume | `make dbx-run` (corre el Job completo, unos minutos) |
| Solo una App | `uv run python scripts/deploy_app.py api` o `map` |
| `rivers_chile.parquet` en el Volume | Subirlo a `/Volumes/workspace/relaves_bronze/raw/interim/` desde `data/interim/` (HydroSHEDS bloquea a Databricks con 403) |

## 3. Guion de demo (5 minutos)

1. **Problema.** 839 depósitos de relaves, recursos de inspección limitados, sin criterio público y reproducible (`docs/06_caso_de_negocio.md`).
2. **Mapa.** Más oscuro = más expuesto. Filtrar por región y estado.
3. **Ranking e incertidumbre.** El puesto 1 tiene intervalo 1 a 26: el orden es estable. Un intervalo ancho significa que el puesto depende de la metodología.
4. **Ficha.** Abrir un depósito: todas las cifras vienen del registro; la narrativa es opcional.
5. **Honestidad.** Es exposición, no probabilidad de falla. Casos históricos reportados tal cual (`docs/05_validacion.md`): El Cobre 1965 en los puestos 64, 87 y 356; Las Palmas 2010 en el 555.
6. **Arquitectura.** `docs/04_arquitectura.md`: Job semanal, Delta bronze/silver/gold, expectations, snapshot parquet, Apps.

## 4. Problemas conocidos

| Síntoma | Causa | Qué hacer |
|---|---|---|
| 401/403 al correr scripts | Token vencido | Generar token nuevo |
| App "STOPPED" | Apagado automático a las 24 h | `make dbx-up` |
| Job falla en `ingest_auxiliary` con 403 | HydroSHEDS bloquea Databricks | Verificar que `rivers_chile.parquet` esté en el Volume |
| Cómputo apagado a mitad de día | Cuota diaria de Free Edition | Esperar al día siguiente |
| `/Workspace` da `Input/output error` | Importar código desde el workspace no es fiable | El código viaja como zip en el Volume (ya resuelto en `bootstrap.py`) |
| Falla de la tarea `seed_check` | Comuna ausente de la semilla NCh433 | Completar `data/semillas/nch433_zonas_comuna.csv` y `make dbx-deploy` |

## 5. Apagar

```bash
make dbx-down
```
