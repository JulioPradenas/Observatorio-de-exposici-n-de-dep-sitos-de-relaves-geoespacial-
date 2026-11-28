# Observatorio de exposición de depósitos de relaves: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Índice compuesto de exposición multiamenaza para los 839 depósitos del Catastro de Relaves Sernageomin 2025, con análisis de incertidumbre, validación contra casos históricos, API, mapa y ficha por depósito.

**Architecture:** Ingesta Python idempotente a `data/raw/` → features geoespaciales en GeoPandas/rasterstats (839 puntos, todo en memoria) → carga a BigQuery Sandbox (bronze) → dbt construye silver/gold con tests y cuarentena → módulo de índice OECD/JRC en Python (base + Monte Carlo) escribe gold → snapshot parquet alimenta FastAPI y Streamlit. Dagster local orquesta. Versión a costo cero, igual que `merma-retail-gcp` (plan gratuito); Cloud Run, GCS y Cloud Scheduler quedan como diseño de producción documentado.

**Tech Stack:** Python 3.12, uv, pandas, geopandas, shapely 2, rasterio, rasterstats, h3 (v4), scikit-learn (HDBSCAN), scipy, requests, google-cloud-bigquery, dbt-bigquery, Dagster, FastAPI, Streamlit + pydeck, google-genai (Gemini, free tier AI Studio), Jinja2, pytest, ruff.

**Spec:** Página Notion "Observatorio de exposición de depósitos de relaves (geoespacial)" — https://app.notion.com/p/42608db507c281c7b37ed56db705c9e2 (incluye la revisión del 27-nov-2026). Copia local en `docs/00_spec.md` (Task 1).

## Hechos verificados el 27-nov-2026 (consulta directa a las fuentes)

- FeatureServer: `count=839`, `maxRecordCount=2000`, geometría nativa en EPSG:3857. Con `outSR=4326` la geometría coincide con `LATITUD`/`LONGITUD` (diferencia máx. 6e-7°). `DATUM` = WGS84 y `HUSO` = 19S en los 839. Lat −46.86 a −20.61, lon −72.67 a −68.44.
- Campos: `OBJECTID, ID, RUT_EMPRES, NOMBRE_EMP, NOMBRE_FAE, NOMBRE_INS, TIPO_DEPOS, RECURSO, TIPO_MINER, CANTIDAD_M, CUT_REG, CUT_PROV, CUT_COM, REGION, PROVINCIA, COMUNA, UTM_NORTE, UTM_ESTE, DATUM, HUSO, LATITUD, LONGITUD, ESTADO_INS, METODO_CON, VOL_ACTUAL, RES_APRUEB, RES_PDC_AP, VOL_AUTORI, TONELAJE_A, TONELAJE_1, FECHA_RES_, FECHA_RES1`.
- `ESTADO_INS`: ABANDONADO 455, INACTIVO 226, ACTIVO 129, EN CONSTRUCCION 19, ELIMINADO 8, EN REVISION 2.
- Magnitud: `VOL_ACTUAL` > 0 solo en 136 (16 %) → **no sirve como indicador base**. `TONELAJE_A` > 0 en 785, `VOL_AUTORI` > 0 en 765; 51 depósitos sin ninguna magnitud > 0.
- `CUT_COM` siempre 5 caracteres, 70 comunas distintas. `ID` único. 362 nombres de empresa, 223 RUT, valor literal `"sin rut conocido"`. Blancos `" "` en `TIPO_DEPOS` (3) y `METODO_CON` (178).
- Casos de control presentes: Las Palmas `0374-7C` (Pencahue, INACTIVO); El Cobre `0694-5C`, `0695-5C`, `0696-5C` (El Soldado, Nogales).
- Descargas (HTTP 200): WorldPop `chl_pop_2025_CN_100m_R2025A_v1.tif` (62 MB), HydroRIVERS `HydroRIVERS_v10_sa_shp.zip` (95 MB), Cochilco anuario xlsx (0,9 MB).

## Global Constraints

- Repo: `~/Documents/relaves-exposicion-cl/`, paquete `src/relaves/`, `uv` para dependencias, `requires-python = ">=3.12"`.
- Ruff igual que merma: `line-length = 140`, `select = ["E","F","I","B","UP","RUF"]`, `ignore = ["RUF001","RUF002","RUF003"]`.
- Identificadores en inglés (funciones, variables, columnas silver/gold); documentos `docs/` en español; README en inglés.
- Se dice **exposición**, nunca "riesgo de falla". El endpoint es `/deposito/{id}/exposicion`, no `/riesgo`.
- CRS: almacenar en EPSG:4326; distancias y buffers en EPSG:32719 (UTM 19S).
- BigQuery Sandbox: sin DML, sin particiones por fecha, tablas expiran a 60 días. Todo se materializa `table` (`CREATE OR REPLACE`); `make rebuild` rehace todo. Datasets `relaves_bronze`, `relaves_silver`, `relaves_gold`, location `southamerica-west1`, proyecto en env `GCP_PROJECT`.
- Sin GCS ni Cloud Run desplegado: se documentan en `docs/04_arquitectura.md` como diseño, no implementado.
- **GCP 100 % gratis (actualización 28-nov-2026, Julio):** proyecto `relaves-516112` (default de `GCP_PROJECT`), sin cuenta de facturación y sin activar APIs de pago. Prohibido: Cloud Storage, streaming inserts (`insert_rows*`, `tabledata.insertAll`), presupuestos/alertas de facturación, Cloud Run/Scheduler/Composer desplegados. Permitido: load jobs desde archivos locales (parquet/CSV vía `load_table_from_dataframe`/`load_table_from_file`), `CREATE OR REPLACE TABLE`, consultas dentro de 1 TB/mes y 10 GB de almacenamiento. Datos crudos solo en disco local (`data/raw/`, ya ignorado por git); las tablas vencen a los 60 días y `make rebuild` las recrea.
- Gemini solo redacta narrativa; toda cifra viene del registro. Modelo en env `GEMINI_MODEL` (default `gemini-2.5-flash`, verificar disponibilidad al implementar). Sin `GEMINI_API_KEY` la ficha usa solo plantilla.
- Semilla aleatoria global `RANDOM_SEED = 20261127`.
- Fuera de alcance: probabilidad de falla, scraping CSN, PGA de GEM, imputación ML de volumen, Power BI (solo si se postula a un aviso que lo pida).

## Review Focus

1. Depósitos sin magnitud (51 con todo en 0/null): se imputan por mediana de `deposit_type` con `magnitude_imputed = True` y se muestran así en API/ficha; nunca quedan como "exposición mínima" en silencio. Test en Task 8.
2. Comuna del catastro ausente de la semilla NCh433 (p. ej. tras una actualización): `dbt build` falla por test `relationships`, no se propaga un null a gold. Test en Task 4 y Task 7.
3. Cambio de esquema del FeatureServer (campo renombrado o eliminado): el extractor aborta con la lista de campos faltantes antes de escribir raw. Test en Task 2.
4. Depósito con buffer sobre océano o nodata del raster: población = 0.0, no NaN. Test en Task 5.
5. ELIMINADO y cuarentena: fuera del ranking pero consultables; la API responde 200 con `ranked: false` y `exclusion_reason`, y 404 solo para IDs inexistentes. Test en Task 13.

---

## Calendario (≈10 h/semana)

| Semana | Tasks |
|---|---|
| 1 | 1, 2 |
| 2 | 3, 4 |
| 3 | 5, 6 |
| 4 | 7 |
| 5 | 8 |
| 6 | 9 |
| 7 | 10, 11 |
| 8 | 12, 13 |
| 9 | 14, 15 |
| 10 | 16 |

---

### Task 1: Scaffolding, configuración y alcance

**Files:**
- Create: `pyproject.toml`, `Makefile`, `.gitignore`, `.env.example`, `src/relaves/__init__.py`, `src/relaves/config.py`
- Create: `docs/00_spec.md` (copia de la página Notion), `docs/01_alcance.md`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces (`relaves.config`): `PATHS` (`raw`, `interim`, `seeds`, `snapshot`: `pathlib.Path` bajo `data/`), `FEATURESERVER_URL: str`, `CATASTRO_FIELDS: tuple[str, ...]` (los 32 campos de "Hechos verificados"), `DOWNLOADS: dict[str, str]` (claves `worldpop`, `hydrorivers`, `cochilco`), `USGS_URL`, `CHILE_BBOX = (-76.0, -56.0, -66.0, -17.0)` (minlon, minlat, maxlon, maxlat), `METRIC_CRS = "EPSG:32719"`, `RANDOM_SEED = 20261127`, `CONTROL_CASES: dict[str, str]` (`{"0374-7C": "Las Palmas 2010", "0694-5C": "El Cobre 1965", "0695-5C": "El Cobre 1965", "0696-5C": "El Cobre 1965"}`), `BQ_DATASETS: dict[str, str]`, `BQ_LOCATION = "southamerica-west1"`.

- [ ] **Step 1: Write the failing test** — `test_catastro_fields_count` (`len(CATASTRO_FIELDS) == 32` y contiene `"TONELAJE_A"`, `"ESTADO_INS"`), `test_control_cases_ids` (4 claves), `test_paths_under_data` (cada `PATHS[k].parts` contiene `"data"`).
- [ ] **Step 2: Run** `uv run pytest tests/test_config.py -v` → FAIL (`ModuleNotFoundError: relaves`).
- [ ] **Step 3: Implement** `config.py`; `pyproject.toml` con dependencias del Tech Stack, grupo `dev` (pytest, ruff, responses), src-layout. `Makefile` con targets `lint`, `test`, `ingest`, `features`, `load`, `dbt`, `score`, `snapshot`, `rebuild` (= todos en orden). `docs/01_alcance.md`: reglas de honestidad (exposición ≠ riesgo; nombres de empresas tal como figuran en fuente pública; versión Sandbox; arquitectura de producción no implementada), público objetivo y criterios de aceptación de Task 16.
- [ ] **Step 4: Run** `uv run pytest tests/test_config.py -v && uv run ruff check .` → PASS, sin errores.
- [ ] **Step 5: Commit** `git init && git add -A && git commit -m "chore: scaffold project, config and scope"`

### Task 2: Extractor del catastro Sernageomin

**Files:**
- Create: `src/relaves/ingest/__init__.py`, `src/relaves/ingest/catastro.py`
- Test: `tests/ingest/test_catastro.py` (HTTP mockeado con `responses`)

**Interfaces:**
- Consumes: `FEATURESERVER_URL`, `CATASTRO_FIELDS`, `PATHS["raw"]`.
- Produces: `fetch_catastro(page_size: int = 2000) -> gpd.GeoDataFrame` (EPSG:4326, columnas = `CATASTRO_FIELDS` + `geometry`); `write_raw_catastro(gdf, run_date: date) -> Path` → `data/raw/catastro/run_date=YYYY-MM-DD/catastro.parquet` (GeoParquet); CLI `python -m relaves.ingest.catastro`.

- [ ] **Step 1: Write the failing tests**
  - `test_paginates_until_no_transfer_limit`: 2 páginas mock (`exceededTransferLimit: true` con 2 features, luego `false` con 1) y `returnCountOnly` = 3 → `len(gdf) == 3`; los requests usan `resultOffset` 0 y 2, `orderByFields=OBJECTID`, `outSR=4326`.
  - `test_count_mismatch_raises`: count 5, features 3 → `ValueError` con "expected 5".
  - `test_missing_fields_raises`: página sin `TONELAJE_A` → `ValueError` cuyo mensaje contiene `"TONELAJE_A"`.
  - `test_geometry_matches_lat_lon`: `abs(gdf.geometry.y - gdf.LATITUD).max() < 1e-5`.
  - `test_write_raw_is_idempotent`: dos llamadas con la misma fecha → mismo path, un solo archivo.
- [ ] **Step 2: Run** `uv run pytest tests/ingest/test_catastro.py -v` → FAIL.
- [ ] **Step 3: Implement** con `requests.Session` y reintentos (`urllib3.Retry`, 3 intentos, backoff 1 s); usar `f=json` (no geojson) para validar `fields` y construir geometría desde `geometry.x/y`.
- [ ] **Step 4: Run** tests → PASS. Luego `uv run python -m relaves.ingest.catastro` → imprime `839 rows` y el path.
- [ ] **Step 5: Commit** `feat(ingest): paginated Sernageomin catastro extractor`

### Task 3: Descargas auxiliares (WorldPop, HydroRIVERS, Cochilco, USGS)

**Files:**
- Create: `src/relaves/ingest/auxiliary.py`
- Test: `tests/ingest/test_auxiliary.py`

**Interfaces:**
- Consumes: `DOWNLOADS`, `USGS_URL`, `CHILE_BBOX`.
- Produces: `download(name: str, url: str, dest_dir: Path) -> Path` (escribe `manifest.json` con `url`, `sha256`, `bytes`, `downloaded_at`; si el archivo existe con el mismo sha256 no descarga); `prepare_rivers(zip_path: Path) -> Path` → `data/interim/rivers_chile.parquet` (HydroRIVERS recortado a `CHILE_BBOX`, columnas `HYRIV_ID, ORD_STRA, DIS_AV_CMS, geometry`); `fetch_usgs_events(min_magnitude: float = 6.0, start: str = "1960-01-01") -> gpd.GeoDataFrame` (`event_id, time_utc, magnitude, depth_km, geometry`); `read_cochilco(xlsx_path: Path) -> pd.DataFrame` (hoja de producción por empresa/faena, columnas `year, company, mine, product, value, unit`).

- [ ] **Step 1: Write the failing tests** — `test_download_skips_when_sha_matches` (segunda llamada no hace request: `responses.calls` == 1), `test_usgs_parser` (GeoJSON fixture de 2 eventos → columnas exactas, `time_utc` tz-aware UTC), `test_prepare_rivers_clips_bbox` (3 líneas sintéticas, una fuera de bbox → quedan 2).
- [ ] **Step 2: Run** `uv run pytest tests/ingest/test_auxiliary.py -v` → FAIL.
- [ ] **Step 3: Implement.** Para `read_cochilco`: inspeccionar primero las hojas (`pd.ExcelFile(...).sheet_names`), fijar en el código el nombre de la hoja y la fila de encabezado encontradas, y dejarlo anotado en `docs/02_fuentes.md` (crear: fuente, URL, licencia, fecha, sha256, campos usados).
- [ ] **Step 4: Run** tests → PASS; `uv run python -m relaves.ingest.auxiliary` → 3 archivos + `rivers_chile.parquet` + `usgs_events.parquet`.
- [ ] **Step 5: Commit** `feat(ingest): auxiliary sources with sha256 manifest`

### Task 4: Semilla de zonificación sísmica NCh433

**Files:**
- Create: `data/semillas/nch433_zonas_comuna.csv` (columnas `cut_comuna,comuna,seismic_zone,source_method`)
- Create: `src/relaves/ingest/seed_check.py`
- Test: `tests/ingest/test_seed_nch433.py`

**Interfaces:**
- Produces: `required_comunas(catastro: pd.DataFrame) -> pd.DataFrame` (únicos `CUT_COM, COMUNA`); `validate_seed(seed: pd.DataFrame, catastro: pd.DataFrame) -> list[str]` (lista de errores; vacía = OK). `seismic_zone ∈ {1,2,3}`, `source_method ∈ {"tabla_4_1","figura_4_1"}`.

- [ ] **Step 1: Write the failing tests** — `test_validate_seed_reports_missing_comuna` (catastro con `"07107"`, semilla sin ella → error contiene `"07107"`), `test_validate_seed_rejects_zone_4`, `test_real_seed_covers_catastro` (lee raw de Task 2 y la semilla real; `validate_seed(...) == []`; se marca `@pytest.mark.data` y se salta si no hay raw).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `seed_check.py`; generar la lista de las 70 comunas con `required_comunas` y completar la semilla a mano: regiones de Coquimbo a Araucanía desde la Tabla 4.1 de NCh433 (`tabla_4_1`); Tarapacá, Antofagasta, Atacama y Aysén desde la Figura 4.1 (`figura_4_1`), usando la posición del depósito respecto de las líneas de zona. Si una comuna cruza dos zonas, asignar la zona del centroide de sus depósitos y anotarlo en `docs/02_fuentes.md`.
- [ ] **Step 4: Run** `uv run pytest tests/ingest/test_seed_nch433.py -v` → PASS (incluido `test_real_seed_covers_catastro`).
- [ ] **Step 5: Commit** `feat(seed): NCh433 seismic zones for the 70 catastro comunas`

### Task 5: Features geoespaciales

**Files:**
- Create: `src/relaves/features/__init__.py`, `src/relaves/features/geo.py`
- Test: `tests/features/test_geo.py` (raster y ríos sintéticos en `tmp_path`)

**Interfaces:**
- Consumes: raw catastro (Task 2), `rivers_chile.parquet`, WorldPop tif, `usgs_events.parquet` (Task 3), `METRIC_CRS`.
- Produces: `population_within(points: gpd.GeoDataFrame, raster_path: Path, radius_m: float) -> pd.Series` (float, sin NaN); `distance_to_nearest_river(points, rivers) -> pd.Series` (metros); `h3_cell(points, resolution: int = 7) -> pd.Series` (str, `h3.latlng_to_cell`); `quakes_within(points, events, radius_m: float = 100_000, min_magnitude: float = 6.0) -> pd.Series` (int); `build_features(...) -> pd.DataFrame` → `data/interim/features_geo.parquet` con columnas `deposit_id, pop_2km, pop_5km, pop_10km, river_distance_m, h3_r7, quakes_m6_100km`.

- [ ] **Step 1: Write the failing tests**
  - `test_population_uniform_raster`: raster EPSG:4326 sintético con valor 1 por píxel de 0,001°, punto al centro, radio 1000 m → resultado dentro de ±10 % del número de píxeles cuyo centro cae en el buffer (calcularlo en el test con el mismo buffer).
  - `test_population_over_nodata_is_zero`: buffer íntegro sobre nodata → `0.0`, `notna()`.
  - `test_river_distance_known_line`: punto en (lat −30, lon −69) y línea N-S en lon −68,99 → `≈ 964 m ± 5`.
  - `test_h3_resolution`: `h3.get_resolution(cell) == 7`.
  - `test_quakes_within_counts_only_inside_radius`.
- [ ] **Step 2: Run** `uv run pytest tests/features -v` → FAIL.
- [ ] **Step 3: Implement.** Buffers en `METRIC_CRS`, reproyectados a 4326 antes de `rasterstats.zonal_stats(stats="sum", all_touched=False, nodata=<del raster>)`; `None` → 0.0. Distancia a ríos con `gpd.sjoin_nearest(..., distance_col=...)` en `METRIC_CRS`.
- [ ] **Step 4: Run** tests → PASS; `make features` → parquet con 839 filas, `df.isna().sum().sum() == 0` impreso.
- [ ] **Step 5: Commit** `feat(features): population, river distance, H3 and quake features`

### Task 6: Carga a BigQuery Sandbox (bronze)

**Files:**
- Create: `src/relaves/load/__init__.py`, `src/relaves/load/bigquery.py`
- Test: `tests/load/test_bigquery.py`

**Interfaces:**
- Consumes: raw catastro, `features_geo.parquet`, Cochilco (`read_cochilco`), `BQ_DATASETS`, `BQ_LOCATION`.
- Produces: `bronze_frames() -> dict[str, pd.DataFrame]` con claves `catastro_relaves` (geometría como WKT en columna `geometry_wkt`), `features_geo`, `cochilco_produccion`; `load_frame(client, df, table_id: str, dry_run: bool = False) -> str` (WRITE_TRUNCATE, `load_table_from_dataframe`); `ensure_datasets(client) -> None` (crea los 3 datasets en `BQ_LOCATION`). CLI `python -m relaves.load.bigquery [--dry-run]`.

- [ ] **Step 1: Write the failing tests** — `test_bronze_frames_keys_and_wkt` (sin columna `geometry` shapely, `geometry_wkt` empieza con `"POINT"`), `test_load_frame_dry_run_does_not_call_client` (client `MagicMock`, `load_table_from_dataframe.assert_not_called()`), `test_load_config_truncates` (inspecciona el `LoadJobConfig` pasado: `write_disposition == "WRITE_TRUNCATE"`), `test_no_streaming_or_gcs` (con `MagicMock`, tras `load_frame` y `ensure_datasets` no se llamó `insert_rows`, `insert_rows_json` ni `insert_rows_from_dataframe`; y `grep -rn "google.cloud.storage\|gs://" src` no devuelve nada), `test_default_project_is_free_sandbox_project` (`GCP_PROJECT` ausente → `ValueError`; el valor de `.env.example` es `relaves-516112`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Autenticación con `gcloud auth application-default login` (documentar en README); sin llaves de servicio. `ensure_datasets` usa `client.create_dataset(..., exists_ok=True)` solo en `relaves-516112`; si el Sandbox no acepta `southamerica-west1`, usar `US` y ledgerlo. Nunca llamar a APIs que exijan billing.
- [ ] **Step 4: Run** tests → PASS; `make load` → `bq query --project_id=relaves-516112 --use_legacy_sql=false 'SELECT COUNT(*) FROM relaves_bronze.catastro_relaves'` devuelve 839.
- [ ] **Step 5: Commit** `feat(load): bronze loads to BigQuery Sandbox`

### Task 7: Modelado dbt (silver/gold, cuarentena, match Cochilco)

**Files:**
- Create: `dbt/dbt_project.yml`, `dbt/profiles.yml.example`, `dbt/seeds/nch433_zonas_comuna.csv` (symlink a `data/semillas/`), `dbt/seeds/state_scores.csv`
- Create: `dbt/models/silver/stg_catastro.sql`, `silver/quarantine_catastro.sql`, `silver/dim_company.sql`, `silver/int_cochilco_match.sql`, `silver/_silver.yml`
- Create: `dbt/models/gold/gold_exposure_indicators.sql`, `gold/gold_cochilco_match_rate.sql`, `gold/_gold.yml`
- Create: `dbt/tests/assert_silver_plus_quarantine_equals_bronze.sql`

**Interfaces:**
- Consumes: tablas bronze de Task 6.
- Produces: `relaves_gold.gold_exposure_indicators` (una fila por depósito rankeable): `deposit_id, company_name, company_rut, facility_name, region, comuna, cut_comuna, deposit_type, construction_method, state, lat, lon, h3_r7, seismic_zone, seismic_ao_g, pop_2km, pop_5km, pop_10km, river_distance_m, authorized_tonnage_t, authorized_volume_m3, current_volume_m3, magnitude_t, magnitude_imputed, state_score, quakes_m6_100km`. `relaves_silver.quarantine_catastro`: `deposit_id, exclusion_reason`. `relaves_gold.gold_cochilco_match_rate`: `n_deposits, n_matched, match_rate, match_rate_abandoned`.

Valores fijados:
- `seismic_ao_g`: zona 1 → 0.20, 2 → 0.30, 3 → 0.40.
- `state_scores.csv`: ABANDONADO 1.00, INACTIVO 0.67, EN REVISION 0.67, ACTIVO 0.33, EN CONSTRUCCION 0.33.
- `exclusion_reason`: `'eliminado'` (ESTADO_INS = ELIMINADO), `'no_coordinates'`, `'outside_chile_bbox'`, `'unknown_state'`.
- Blancos `TRIM(x) = ''` → `NULL`; `RUT_EMPRES = 'sin rut conocido'` → `NULL`.
- `magnitude_t` = `TONELAJE_A` si > 0; si no, mediana de `TONELAJE_A > 0` por `deposit_type`; si el tipo no tiene, mediana global. `magnitude_imputed` = TRUE en esos casos.
- Normalización de empresa (`company_key`): mayúsculas, sin tildes, sin puntuación, sin sufijos `S.A.`, `SPA`, `LTDA`, `CIA`, `SOC`, `SOCIEDAD`, `COMPAÑIA`, `MINERA`. Match Cochilco por `company_key`.

- [ ] **Step 1: Write tests in `_silver.yml` / `_gold.yml`** — `unique` + `not_null` en `deposit_id`; `accepted_values` de `state` (5 valores sin ELIMINADO); `relationships` `cut_comuna → ref('nch433_zonas_comuna').cut_comuna`; `not_null` en `seismic_ao_g, pop_5km, river_distance_m, magnitude_t, state_score`; `accepted_values` en `exclusion_reason`; test singular silver + cuarentena = bronze (839).
- [ ] **Step 2: Run** `cd dbt && uv run dbt build` → FAIL (modelos inexistentes).
- [ ] **Step 3: Implement** los modelos, todos `materialized: table` (sin `incremental`/`snapshot`/`merge`: el Sandbox no admite DML). En `dbt_project.yml`, `+labels: {project: relaves}`. `profiles.yml.example`: `method: oauth`, `project: relaves-516112`, `location` igual a `BQ_LOCATION`, sin keyfile. Los seeds se cargan con load jobs, compatibles con el Sandbox.
- [ ] **Step 4: Run** `uv run dbt build` → todos los tests PASS; `SELECT COUNT(*) FROM relaves_silver.quarantine_catastro WHERE exclusion_reason='eliminado'` = 8; `SELECT * FROM relaves_gold.gold_cochilco_match_rate` imprime la tasa (se reporta tal cual, aunque sea baja). `uv run dbt docs generate` sin errores.
- [ ] **Step 5: Commit** `feat(dbt): silver/gold models, quarantine and Cochilco match rate`

### Task 8: Índice compuesto (escenario base)

**Files:**
- Create: `src/relaves/index/__init__.py`, `src/relaves/index/composite.py`
- Test: `tests/index/test_composite.py`

**Interfaces:**
- Consumes: DataFrame con las columnas de `gold_exposure_indicators`.
- Produces:
  - `@dataclass(frozen=True) IndexSpec`: `normalization: Literal["minmax","zscore","rank"] = "minmax"`, `weights: tuple[float, ...] = (0.2,)*5`, `aggregation: Literal["arithmetic","geometric"] = "arithmetic"`, `pop_radius_km: Literal[2,5,10] = 5`, `river_decay_m: float = 5000.0`, `magnitude_source: Literal["tonnage","volume"] = "tonnage"`.
  - `INDICATORS = ("seismic", "population", "water", "magnitude", "state")`.
  - `indicator_matrix(df, spec) -> pd.DataFrame` (index `deposit_id`, columnas `INDICATORS`): seismic = `seismic_ao_g`; population = `log1p(pop_{r}km)`; water = `exp(-river_distance_m / river_decay_m)`; magnitude = `log1p(magnitude_t)` o `log1p(authorized_volume_m3)` imputado igual que en dbt; state = `state_score`.
  - `normalize(matrix, method) -> pd.DataFrame` en [0, 1] (zscore se reescala min-max; rank = percentil `rank(pct=True)`).
  - `compute_index(df, spec = IndexSpec()) -> pd.DataFrame` con `deposit_id, exposure_index (0–100), rank (1 = más expuesto, method="min")` + las 5 columnas normalizadas.
  - Geométrica: `prod((x + 0.01) ** w) ` reescalada a 0–100.

- [ ] **Step 1: Write the failing tests** — `test_minmax_bounds`, `test_weights_must_sum_to_one` (`ValueError`), `test_higher_values_rank_first` (depósito dominante en los 5 indicadores → `rank == 1`), `test_geometric_penalizes_zero` (A = (1,1,1,1,0), B = (0.8,)*5 → B supera a A en geométrica, A a B en aritmética), `test_imputed_magnitude_not_minimum` (fila con `magnitude_imputed=True` tiene magnitud normalizada > 0 cuando la mediana de su tipo es > mínimo), `test_ties_share_rank`.
- [ ] **Step 2: Run** `uv run pytest tests/index/test_composite.py -v` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(index): OECD/JRC composite exposure index`

### Task 9: Incertidumbre y sensibilidad

**Files:**
- Create: `src/relaves/index/uncertainty.py`
- Test: `tests/index/test_uncertainty.py`

**Interfaces:**
- Consumes: `IndexSpec`, `compute_index`, `INDICATORS` (Task 8).
- Produces:
  - `sample_specs(n: int = 1000, seed: int = RANDOM_SEED) -> list[IndexSpec]`: normalización uniforme en 3, pesos `Dirichlet([5]*5)`, agregación uniforme en 2, radio en {2,5,10}, decaimiento en {2000, 5000, 10000}, magnitud en {tonnage, volume}. El primer elemento es siempre `IndexSpec()`.
  - `monte_carlo(df, specs) -> pd.DataFrame`: `deposit_id, base_rank, median_rank, p05_rank, p95_rank, share_top50`.
  - `drop_one_sensitivity(df) -> pd.DataFrame`: `dropped_indicator, spearman_vs_base` (pesos reasignados en partes iguales a los 4 restantes).
  - `indicator_correlation(df) -> pd.DataFrame` (Spearman 5×5 de la matriz base, para la etapa de análisis multivariado OECD).

- [ ] **Step 1: Write the failing tests** — `test_first_spec_is_base`, `test_reproducible_with_seed` (dos llamadas iguales), `test_degenerate_space_collapses` (`specs=[IndexSpec()]*10` → `p05_rank == p95_rank == base_rank`), `test_share_top50_in_unit_interval`, `test_drop_one_returns_five_rows`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS; con datos reales (≈830 filas × 1000 escenarios) termina en < 60 s.
- [ ] **Step 5: Commit** `feat(index): Monte Carlo uncertainty and drop-one sensitivity`

### Task 10: Validación histórica y clustering espacial

**Files:**
- Create: `src/relaves/index/validation.py`, `src/relaves/index/clustering.py`
- Test: `tests/index/test_validation.py`, `tests/index/test_clustering.py`

**Interfaces:**
- Consumes: salidas de Tasks 8 y 9, `CONTROL_CASES`.
- Produces: `control_case_report(index_df, mc_df, cases = CONTROL_CASES) -> pd.DataFrame` (`deposit_id, event, present, base_rank, percentile, p05_rank, p95_rank`; `present=False` con NaN si el ID no está rankeado); `render_validation_md(report, n_ranked: int) -> str`; `spatial_clusters(df, min_cluster_size: int = 5) -> pd.Series` (`sklearn.cluster.HDBSCAN(metric="haversine")` sobre radianes `[lat, lon]`, −1 = ruido).

- [ ] **Step 1: Write the failing tests** — `test_missing_control_case_flagged` (`present == False`, sin excepción), `test_percentile_top_is_high` (rank 1 de 100 → percentile 99 o 100), `test_two_blobs_two_clusters` (dos nubes de 20 puntos a 300 km → 2 etiquetas ≥ 0), `test_markdown_mentions_each_case`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** El reporte no asume que los casos queden arriba: es un hallazgo; el markdown dice en qué percentil quedaron y por qué (qué indicadores pesan). Recordar en el texto que Las Palmas falló por licuefacción en 2010 y El Cobre en 1965, y que el índice mide exposición actual, no reconstruye las condiciones de esos años.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(index): historical control cases and HDBSCAN clusters`

### Task 11: Runner de scoring y snapshot

**Files:**
- Create: `src/relaves/index/run.py`
- Test: `tests/index/test_run.py`

**Interfaces:**
- Consumes: Tasks 6, 8, 9, 10.
- Produces: `run_scoring(indicators: pd.DataFrame) -> dict[str, pd.DataFrame]` con claves `gold_exposure_index` (base + MC + `cluster_id`), `gold_index_sensitivity`, `gold_indicator_correlation`, `gold_control_cases`; CLI `python -m relaves.index.run` que lee `relaves_gold.gold_exposure_indicators`, escribe las 4 tablas con `load_frame`, genera `docs/05_validacion.md` y exporta el snapshot `data/snapshot/{indicators,exposure_index,quarantine}.parquet` (lo que usan API y app, para que sigan funcionando cuando expire el Sandbox).

- [ ] **Step 1: Write the failing test** — `test_run_scoring_outputs` con 30 filas sintéticas: 4 claves, `gold_exposure_index` tiene 30 filas y columnas `rank, median_rank, p05_rank, p95_rank, cluster_id`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS; `make score snapshot` → 4 tablas en `relaves_gold` y 3 parquet.
- [ ] **Step 5: Commit** `feat(index): scoring runner, gold tables and local snapshot`

### Task 12: Ficha por depósito (plantilla + Gemini)

**Files:**
- Create: `src/relaves/fichas/__init__.py`, `src/relaves/fichas/facts.py`, `src/relaves/fichas/narrative.py`, `src/relaves/fichas/templates/ficha.md.j2`
- Test: `tests/fichas/test_narrative.py`

**Interfaces:**
- Consumes: snapshot de Task 11.
- Produces: `build_facts(deposit_id: str, snapshot_dir: Path) -> dict` (todas las cifras ya formateadas como str, más `sources`: lista de fuentes con fecha); `render_ficha(facts: dict, narrative: str | None) -> str` (markdown); `generate_narrative(facts: dict, client=None) -> str | None`; `numbers_are_grounded(text: str, facts: dict) -> bool` (todo número del texto, normalizado `1.234,5`/`1234.5`, aparece en algún valor de `facts`).
- Prompt fijado: "Redacta 3 a 4 oraciones en español sobre la exposición de este depósito usando solo estos datos. No agregues cifras que no estén en los datos. No hables de probabilidad de falla." + JSON de facts.

- [ ] **Step 1: Write the failing tests** — `test_grounding_rejects_invented_number` ("viven 12.000 personas" con facts sin 12000 → False), `test_grounding_accepts_formatted_number` (facts `pop_5km="1.234"`, texto "1.234 personas" → True), `test_no_api_key_returns_none` (env sin `GEMINI_API_KEY` → None y `render_ficha` igual produce markdown con todas las cifras), `test_ungrounded_narrative_falls_back` (client mock que devuelve número inventado → `generate_narrative` devuelve None), `test_ficha_never_says_riesgo_de_falla`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** con `google.genai.Client().models.generate_content(model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"), ...)`, temperatura 0.2.
- [ ] **Step 4: Run** → PASS; generar fichas de los 4 casos de control en `docs/fichas_ejemplo/`.
- [ ] **Step 5: Commit** `feat(fichas): templated deposit sheet with grounded Gemini narrative`

### Task 13: API FastAPI

**Files:**
- Create: `src/relaves/api/__init__.py`, `src/relaves/api/main.py`, `Dockerfile`
- Test: `tests/api/test_api.py` (`fastapi.testclient.TestClient`, snapshot fixture en `tmp_path`)

**Interfaces:**
- Consumes: snapshot (Task 11), `build_facts`, `render_ficha`, `generate_narrative` (Task 12).
- Produces: `app = FastAPI()`; `GET /depositos?region=&state=&limit=50` → lista ordenada por `rank` (`deposit_id, facility_name, company_name, region, state, exposure_index, rank, p05_rank, p95_rank`); `GET /deposito/{id}/exposicion` → indicadores normalizados, índice, intervalo, `magnitude_imputed`, `ranked: bool`, `exclusion_reason: str | None`; `GET /deposito/{id}/ficha` → `text/markdown`; `GET /health`. Snapshot dir por env `SNAPSHOT_DIR` (default `data/snapshot`).

- [ ] **Step 1: Write the failing tests** — `test_list_sorted_by_rank`, `test_filter_by_region`, `test_exposicion_known_id`, `test_excluded_deposit_returns_200_unranked` (ID en quarantine → `ranked is False`, `exclusion_reason == "eliminado"`), `test_unknown_id_404`, `test_ficha_is_markdown`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**; `Dockerfile` sobre `python:3.12-slim` con `uv sync --frozen --no-dev`, `CMD uvicorn relaves.api.main:app --host 0.0.0.0 --port ${PORT:-8080}` (listo para Cloud Run, no desplegado).
- [ ] **Step 4: Run** tests → PASS; `docker build -t relaves-api . && docker run -p 8080:8080 relaves-api` y `curl localhost:8080/deposito/0374-7C/exposicion` responde JSON.
- [ ] **Step 5: Commit** `feat(api): exposure endpoints over local snapshot`

### Task 14: App Streamlit con mapa

**Files:**
- Create: `src/relaves/app/streamlit_app.py`
- Test: `tests/app/test_streamlit_app.py` (`streamlit.testing.v1.AppTest`)

**Interfaces:**
- Consumes: snapshot (Task 11), `build_facts`/`render_ficha` (Task 12).
- Produces: página con (1) filtros región/estado, (2) mapa pydeck `ScatterplotLayer` coloreado por `exposure_index` (escala secuencial) + `H3HexagonLayer` opcional por `h3_r7`, (3) tabla top-N con intervalo `p05–p95`, (4) gráfico de rangos con barras de incertidumbre para el top 30, (5) ficha del depósito seleccionado, (6) nota fija "Índice de exposición, no probabilidad de falla".

- [ ] **Step 1: Write the failing test** — `test_app_renders_without_exceptions` (`AppTest.from_file(...).run()`, `not at.exception`, existe un `st.dataframe`) y `test_disclaimer_present`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** (cargar la skill `dataviz` antes de elegir colores).
- [ ] **Step 4: Run** → PASS; `uv run streamlit run src/relaves/app/streamlit_app.py` y revisar a mano el mapa y la ficha de `0694-5C`.
- [ ] **Step 5: Commit** `feat(app): Streamlit exposure map and deposit sheet`

### Task 15: Orquestación Dagster

**Files:**
- Create: `src/relaves/orchestration/__init__.py`, `src/relaves/orchestration/definitions.py`
- Modify: `pyproject.toml` (`[tool.dagster] module_name = "relaves.orchestration.definitions"`), `Makefile` (`rebuild` llama a `dagster asset materialize --select '*'`)
- Test: `tests/orchestration/test_definitions.py`

**Interfaces:**
- Consumes: CLIs/funciones de Tasks 2–11.
- Produces: assets `raw_catastro`, `raw_auxiliary`, `features_geo`, `bronze_tables`, `dbt_models` (vía `dagster-dbt`, `@dbt_assets`), `gold_scoring`, `snapshot`; `ScheduleDefinition` semanal (`"0 6 * * 1"`, `America/Santiago`); `defs: Definitions`.

- [ ] **Step 1: Write the failing test** — `test_definitions_load` (`defs.get_all_asset_specs()` incluye los 6 assets Python) y `test_dependency_order` (`gold_scoring` depende transitivamente de `features_geo` y de los modelos dbt).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS; `uv run dagster dev` y materializar todo una vez desde la UI sin fallas.
- [ ] **Step 5: Commit** `feat(orchestration): Dagster assets and weekly schedule`

### Task 16: Entregables: README, reporte ejecutivo, arquitectura de producción

**Files:**
- Create: `README.md` (inglés), `docs/03_metodologia.md`, `docs/04_arquitectura.md`, `docs/06_caso_de_negocio.md`, `.github/workflows/ci.yml`
- Modify: `docs/01_alcance.md` (marcar criterios de aceptación cumplidos)

**Interfaces:**
- Consumes: todo lo anterior.

- [ ] **Step 1: CI** — `ci.yml` con `uv sync`, `ruff check`, `pytest -m "not data"` en push/PR. Verificar con `act` o un push: job verde.
- [ ] **Step 2: Metodología** (`03_metodologia.md`): las 10 etapas del Handbook OECD/JRC mapeadas a lo implementado (marco teórico → GISTM consecuencias; selección de datos; imputación; análisis multivariado = matriz de correlación; normalización; pesos y agregación; incertidumbre y sensibilidad = Task 9; vuelta a los datos; vínculos con otros indicadores; visualización). Incluir la tabla de valores fijados de Task 7 y Task 8 y la tasa de match Cochilco.
- [ ] **Step 3: Arquitectura** (`04_arquitectura.md`): diagrama de producción (Cloud Run Jobs, GCS raw, BigQuery con facturación y particiones, Cloud Scheduler, Cloud Run para la API) y tabla "componente de producción → reemplazo en esta versión".
- [ ] **Step 4: Reporte ejecutivo en Looker Studio** sobre `relaves_gold.gold_exposure_index`: página 1 KPIs (depósitos rankeados, % abandonados en top 50, población total a 5 km del top 50), página 2 mapa, página 3 casos de control. Guardar capturas en `docs/img/` (el Sandbox expira) y un video corto de la demo.
- [ ] **Step 5: README y caso de negocio** — README en inglés: problema, disclaimer exposición ≠ riesgo, arquitectura, cómo correr (`make rebuild`), resultados con capturas, limitaciones (NCh433 por comuna, 51 magnitudes imputadas, match Cochilco, HydroRIVERS no incluye quebradas secas menores). `06_caso_de_negocio.md`: una página dirigida a un fiscalizador o consultora ambiental.
- [ ] **Step 6: Verificar criterios de aceptación** — `make rebuild` desde cero termina sin errores; `uv run pytest` verde; `dbt build` verde; README enlaza capturas que existen (`ls docs/img`).
- [ ] **Step 7: Commit** `docs: README, methodology, production architecture and business case`
