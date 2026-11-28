# Observatorio de exposición de depósitos de relaves: adaptación a Databricks Free Edition

> Reemplaza las Tasks 6, 7, 13, 14, 15 y 16 del plan `2026-11-27-observatorio-relaves.md` y ajusta 5, 11 y 12. Las Tasks 1 a 4 y 8 a 10 no cambian. Task 1 a 3 ya están implementadas.

**Goal:** mismo producto (índice de exposición multiamenaza para los 839 depósitos, incertidumbre, validación histórica, API, mapa, ficha), 100 % dentro de Databricks Free Edition, sin GCP.

**Architecture:** extractores Python (ya escritos) corren como tareas de un Lakeflow Job y escriben crudo a un Volume de Unity Catalog → features geoespaciales en Python serverless → bronze Delta → Lakeflow Declarative Pipeline en SQL construye silver/gold con expectations y cuarentena → scoring Python (índice base + Monte Carlo) escribe gold Delta y un snapshot parquet en el Volume → Databricks Apps sirven FastAPI y Streamlit. Narrativa de la ficha con Foundation Model API del workspace (sin API key externa).

## Hechos verificados el 28-nov-2026 (smoke test `databricks/00_smoke_test.py`, 22 de 22 PASS)

- Serverless con `%pip install geopandas rasterio rasterstats h3 pyarrow requests scikit-learn scipy`: geopandas 1.2.0, rasterio 1.5.2, rasterstats 0.21.0, h3 4.5.1, scikit-learn 1.7.2. `zonal_stats` sobre buffer UTM, `sjoin_nearest` (964 m) y `HDBSCAN(metric="haversine")` funcionan.
- Salida a internet: Sernageomin FeatureServer (200), USGS (206), WorldPop (200), Cochilco (200), PyPI (206) y `generativelanguage.googleapis.com` (404 en la raíz, o sea alcanzable) responden. **HydroSHEDS devolvió 403** desde Databricks, también con User-Agent de navegador (reintentado el 28-nov-2026), mientras que desde el Mac responde 206. Decisión: `rivers_chile.parquet` (133 094 tramos, 6,5 MB, EPSG:4326, columnas `HYRIV_ID, ORD_STRA, DIS_AV_CMS, geometry`) se sube una vez a `/Volumes/workspace/relaves_bronze/raw/interim/` desde el Mac; `relaves.ingest.auxiliary.main` omite la descarga de HydroRIVERS cuando ese parquet ya existe.
- SQL nativo: `h3_longlatash3`, `st_point`, `st_distance` (grados, planar), `st_distancesphere` (metros), `st_buffer` y `median` existen.
- Unity Catalog: crear schema, Volume, escribir/leer archivo, tabla Delta y `MERGE` funcionan. Catálogo por defecto: `workspace`.
- `serving_endpoints.list()` devuelve 11 endpoints (`databricks-gpt-oss-120b`, `databricks-gpt-oss-20b`, `databricks-qwen3-next-80b-a3b-instruct`, entre otros).
- Límites publicados: 1 SQL warehouse 2X-Small, 5 tareas de Job concurrentes, 1 pipeline activo por tipo, 3 Databricks Apps (cada una se apaga a las 24 h), cuota diaria de cómputo sin número (si se excede, el cómputo se apaga lo que queda del día).

## Global Constraints (cambios respecto del plan original)

- Se mantienen: src-layout, ruff, identificadores en inglés, "exposición" nunca "riesgo", CRS 4326 / `EPSG:32719`, `RANDOM_SEED`, Gemini → ahora LLM solo redacta narrativa, toda cifra viene del registro.
- Namespaces: catálogo `workspace` (env `DBX_CATALOG`), schemas `relaves_bronze`, `relaves_silver`, `relaves_gold`; Volume crudo `workspace.relaves_bronze.raw` → `/Volumes/workspace/relaves_bronze/raw/`.
- Se eliminan: BigQuery, GCP, dbt, Dagster, Dockerfile, Looker Studio. Sin llaves ni tokens en el repo.
- `PATHS` en `config.py` pasa a resolverse según entorno: si existe `DATABRICKS_RUNTIME_VERSION` usa `/Volumes/...`, si no usa `data/` local. Permite seguir desarrollando y testeando en el Mac.
- Código al workspace: zip de `src/relaves` y `data/semillas` subido al Volume (`scripts/deploy_databricks.py`), extraído a `/tmp` por `databricks/bootstrap.py`. Los Git folders se descartaron: desde jobs serverless `/Workspace/...` devolvió `Input/output error` en archivos distintos en cada ejecución (verificado el 28-nov-2026). Notebooks por `workspace.import_`; jobs de un solo uso por `scripts/run_databricks.py`. Entorno serverless versión 4 (Python 3.12, pandas 2.2.3, pyarrow 19).
- Task 7 verificada en el workspace el 28-nov-2026 (pipeline `relaves_silver_gold`, serverless, 8 datasets): silver 831 + cuarentena 8 (`eliminado`) = 839; gold 831 filas únicas; 0 comunas fuera de la semilla; match Cochilco 7,22 % (60 de 831; 4,18 % en abandonados); 54 magnitudes imputadas (por tonelaje autorizado); estados 455/226/129/19/2; control Las Palmas y El Cobre presentes con zona 3.
- Task 6 verificada en el workspace el 28-nov-2026: `catastro_relaves` 839, `features_geo` 839, `cochilco_produccion` 962, `nch433_zonas_comuna` 70, `state_scores` 5.
- Fuera de alcance igual que antes.

## Review Focus (adaptado)

1. Depósitos sin magnitud: igual que antes (imputación por mediana de tipo, `magnitude_imputed`).
2. Comuna ausente de la semilla NCh433: falla la actualización del pipeline por expectation `seismic_ao_g IS NOT NULL` con `ON VIOLATION FAIL UPDATE`, y además la tarea `seed_check` aborta el Job antes de cargar nada.
3. Cambio de esquema del FeatureServer: el extractor aborta antes de escribir crudo (ya implementado).
4. Población en océano/nodata = 0.0, no NaN (Task 5).
5. ELIMINADO y cuarentena: fuera del ranking pero consultables; la API responde 200 con `ranked: false` y 404 solo para IDs inexistentes.

## Calendario (≈10 h/semana)

| Semana | Tasks |
|---|---|
| 1 | 1, 2, 3 (hechas) |
| 2 | 4, 5, D0 |
| 3 | 6 |
| 4 | 7 |
| 5 | 8 |
| 6 | 9 |
| 7 | 10, 11 |
| 8 | 12, 13 |
| 9 | 14, 15 |
| 10 | 16 |

---

### Task D0: Workspace y puente de entorno (nueva, antes de Task 6)

**Files:**
- Modify: `src/relaves/config.py` (rutas por entorno, `DBX_CATALOG`, `DBX_SCHEMAS`, `LLM_ENDPOINT`), `.env.example`
- Create: `databricks/README.md` (pasos de conexión), `databricks/bootstrap.py` (celda común: `sys.path`, imports)
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing tests** — `test_paths_use_volume_when_in_databricks` (con `monkeypatch.setenv("DATABRICKS_RUNTIME_VERSION", "17.0")` y `importlib.reload`, `PATHS["raw"]` empieza con `/Volumes/workspace/`), `test_paths_local_by_default`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Crear Git folder en el workspace apuntando al repo; ejecutar `00_smoke_test.py` otra vez desde ahí para confirmar que `import relaves` funciona.
- [ ] **Step 4: Run** tests → PASS; `from relaves.config import PATHS` en un notebook imprime rutas `/Volumes/...`.
- [ ] **Step 5: Commit** `feat(config): environment-aware paths for Databricks Volumes`

### Task 5 (ajuste): Features geoespaciales

Sin cambios de lógica (Python: `rasterstats`, `sjoin_nearest` en UTM, `h3` Python). Cambios: lee raw desde `PATHS`; la distancia a ríos NO se reemplaza por `st_distancesphere` (el smoke test dio 963 m contra 964 m en UTM y los ríos son líneas). `h3_r7` se guarda como string (`h3.latlng_to_cell`); en SQL se usa `h3_h3tostring(h3_longlatash3(...))` solo si hace falta. Salida a `PATHS["interim"]/features_geo.parquet`. Tests y commit como en el plan original.

### Task 6 (reemplaza): Carga bronze a Delta

**Files:**
- Create: `src/relaves/load/delta.py`, `databricks/06_load_bronze.py`
- Test: `tests/load/test_delta.py` (Spark mockeado con `MagicMock`)

**Interfaces:**
- Consumes: raw catastro, `features_geo.parquet`, `read_cochilco`, `DBX_CATALOG`, `DBX_SCHEMAS`.
- Produces: `bronze_frames() -> dict[str, pd.DataFrame]` (claves `catastro_relaves` con `geometry_wkt`, `features_geo`, `cochilco_produccion`; igual que antes); `write_table(spark, df, table_id: str, dry_run: bool = False) -> str` (`saveAsTable`, modo `overwrite`, `overwriteSchema=true`); `ensure_schemas(spark) -> None` (`CREATE SCHEMA IF NOT EXISTS` ×3 y `CREATE VOLUME IF NOT EXISTS`); `load_seeds(spark)` (CSV `nch433_zonas_comuna` y `state_scores` → tablas Delta en `relaves_silver`).

- [ ] **Step 1: Write the failing tests** — `test_bronze_frames_keys_and_wkt` (como antes), `test_write_table_dry_run_does_not_touch_spark`, `test_write_table_overwrites` (el `DataFrameWriter` recibe `mode("overwrite")`), `test_no_secrets_in_repo` (`grep -rnE "AIza|dapi[0-9a-f]{20}|BEGIN PRIVATE KEY" src databricks` vacío), `test_table_ids_use_configured_catalog`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Notebook `06_load_bronze.py` llama a las funciones; sin `insert` fila a fila.
- [ ] **Step 4: Run** tests → PASS; en el workspace `SELECT COUNT(*) FROM workspace.relaves_bronze.catastro_relaves` = 839.
- [ ] **Step 5: Commit** `feat(load): bronze Delta tables in Unity Catalog`

### Task 7 (reemplaza): Silver/gold con Lakeflow Declarative Pipelines (SQL)

**Files:**
- Create: `databricks/pipelines/relaves/01_stg_catastro.sql`, `02_quarantine_catastro.sql`, `03_dim_company.sql`, `04_int_cochilco_match.sql`, `05_gold_exposure_indicators.sql`, `06_gold_cochilco_match_rate.sql`
- Create: `src/relaves/ingest/seed_check.py` ya existe desde Task 4; se invoca como tarea del Job
- Test: `tests/sql/test_pipeline_sql.py` (valida sintaxis con `sqlglot` dialecto `databricks` y que cada archivo declare las expectations esperadas); validación real en el workspace

**Interfaces:**
- Consumes: bronze (Task 6) y seeds `nch433_zonas_comuna`, `state_scores`.
- Produces: mismas tablas y columnas que en el plan original: `relaves_gold.gold_exposure_indicators`, `relaves_silver.quarantine_catastro (deposit_id, exclusion_reason)`, `relaves_gold.gold_cochilco_match_rate`. Valores fijados (zona→`seismic_ao_g`, `state_scores`, `exclusion_reason`, blancos a NULL, `magnitude_t` con mediana por `deposit_type`, `company_key`) idénticos.

Equivalencias respecto de dbt:
- `unique`/`not_null`/`accepted_values` → `CONSTRAINT ... EXPECT (...) ON VIOLATION FAIL UPDATE`.
- `relationships` (cross-table) → la tarea `seed_check` del Job y la expectation `seismic_ao_g IS NOT NULL` (join izquierdo con la semilla).
- Test singular silver + cuarentena = bronze → expectation en una vista de control `check_counts` (`COUNT(*)` de silver + cuarentena = 839) con `FAIL UPDATE`.
- Cuarentena = vista materializada con el filtro inverso de silver.
- Normalización de empresa en Spark SQL: `translate(upper(x), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')`, `regexp_replace` de puntuación y de sufijos `S.A.`, `SPA`, `LTDA`, `CIA`, `SOC`, `SOCIEDAD`, `COMPAÑIA`, `MINERA`.
- Mediana: `median(TONELAJE_A) FILTER (WHERE TONELAJE_A > 0)` por `deposit_type`.
- Todo `MATERIALIZED VIEW` (refresh completo); `MERGE` queda disponible pero no hace falta.

- [ ] **Step 1: Write the failing tests** — `test_sql_files_parse` (sqlglot, dialecto `databricks`), `test_expectations_declared` (cada tabla gold contiene `EXPECT` para `deposit_id`, `seismic_ao_g`, `pop_5km`, `river_distance_m`, `magnitude_t`, `state_score`), `test_no_dbt_jinja` (sin `{{`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** los SQL con nombres calificados `workspace.relaves_silver.*` y `workspace.relaves_gold.*` (verificar en el workspace que el pipeline permite publicar en varios schemas; si no, un pipeline por schema).
- [ ] **Step 4: Run** tests → PASS; crear el pipeline en la UI, ejecutarlo: todas las expectations en verde; `SELECT COUNT(*) FROM workspace.relaves_silver.quarantine_catastro WHERE exclusion_reason = 'eliminado'` = 8; `SELECT * FROM workspace.relaves_gold.gold_cochilco_match_rate` (se reporta tal cual).
- [ ] **Step 5: Commit** `feat(pipeline): Lakeflow SQL silver/gold with expectations and quarantine`

### Tasks 8 a 10: sin cambios

Python puro sobre pandas/numpy. Se ejecutan en serverless sin modificar el código.

### Task 11 (ajuste): Runner de scoring y snapshot

`run_scoring` igual. Cambios en el CLI: lee `workspace.relaves_gold.gold_exposure_indicators` con `spark.table(...).toPandas()`, escribe las 4 tablas gold con `write_table` (Task 6), genera `docs/05_validacion.md` y exporta el snapshot parquet a `PATHS["snapshot"]` (Volume). Test igual que en el plan original.

### Task 12 (ajuste): Ficha por depósito con Foundation Model API

Cambios: `generate_narrative(facts, client=None)` usa el cliente OpenAI-compatible del SDK (`WorkspaceClient().serving_endpoints.get_open_ai_client()`) con `model=os.environ.get("LLM_ENDPOINT", "databricks-gpt-oss-120b")`, temperatura 0.2. Los modelos `gpt-oss` pueden devolver el contenido como lista de bloques (razonamiento + texto): extraer solo el bloque de texto. Sin credenciales de workspace (ejecución local) devuelve `None` y la ficha usa solo plantilla. `numbers_are_grounded` y los demás tests no cambian; agregar `test_reasoning_blocks_are_ignored`. Antes de implementar, verificar en el workspace que el endpoint elegido responde en Free Edition y fijar el modelo definitivo.

### Task 13 (ajuste): API FastAPI como Databricks App

**Files:** `src/relaves/api/main.py` (sin cambios de lógica), `databricks/apps/api/app.yaml`, `databricks/apps/api/requirements.txt`; eliminar `Dockerfile`.

- Lee el snapshot desde `SNAPSHOT_DIR`; en la App se copia el snapshot (≈ cientos de KB) dentro del paquete de la App en el despliegue, para no depender de permisos sobre el Volume ni de un warehouse activo. Tests de la API iguales al plan original.
- Step 4: desplegar la App y `curl` con el token de la App a `/deposito/0374-7C/exposicion`.
- Commit `feat(api): exposure endpoints deployed as Databricks App`.

### Task 14 (ajuste): Streamlit como Databricks App

Misma app y mismos tests `AppTest`; segunda App (`databricks/apps/map/`). Se documenta que las Apps se apagan a las 24 h en Free Edition: se guardan capturas y un video corto de la demo en `docs/img/`.

### Task 15 (reemplaza): Orquestación con Lakeflow Jobs

**Files:**
- Create: `databricks/databricks.yml` (Declarative Automation Bundle), `databricks/resources/relaves_job.yml`
- Test: `tests/orchestration/test_job_definition.py` (carga el YAML y valida)

**Interfaces:** Job `relaves_weekly` con tareas en orden: `ingest_catastro` → `ingest_auxiliary` → `seed_check` → `features_geo` → `load_bronze` → `pipeline_silver_gold` (tarea de pipeline) → `scoring_snapshot`. Cron `0 0 6 ? * MON` (formato Quartz) con `America/Santiago`. Máximo 5 tareas concurrentes (el flujo es secuencial). `Makefile`: `make rebuild` ejecuta `databricks bundle run relaves_weekly`.

- [ ] **Step 1: Write the failing tests** — `test_job_has_expected_task_order`, `test_schedule_is_weekly_monday_santiago`, `test_no_task_depends_on_missing_task`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Verificar `databricks bundle validate` con el CLI autenticado contra Free Edition; si el bundle no está disponible, crear el Job en la UI y exportar su JSON a `databricks/resources/relaves_job.json`.
- [ ] **Step 4: Run** tests → PASS; correr el Job completo una vez sin fallas.
- [ ] **Step 5: Commit** `feat(orchestration): Lakeflow Job with weekly schedule`

### Task 16 (ajuste): Entregables

- CI (`ci.yml`): `uv sync`, `ruff check`, `pytest -m "not data"` (sin dependencias de Spark real).
- `03_metodologia.md` igual (10 etapas OECD/JRC).
- `04_arquitectura.md`: diagrama de la versión Databricks y tabla "componente de producción → reemplazo en esta versión" (Cloud Run/Lakeflow en workspace de pago, Auto Loader, particiones, etc.).
- Reporte ejecutivo: AI/BI Dashboard sobre `relaves_gold.gold_exposure_index` si está disponible en Free Edition (no verificado); si no, una página en la app Streamlit. Capturas en `docs/img/` y video.
- README (inglés) con cómo reproducir: crear workspace Free Edition, Git folder, `databricks bundle run`; limitaciones (NCh433 por comuna, 51 magnitudes imputadas, match Cochilco, HydroRIVERS sin quebradas menores, Apps con apagado a las 24 h, cuota diaria).
- `06_caso_de_negocio.md` igual.
