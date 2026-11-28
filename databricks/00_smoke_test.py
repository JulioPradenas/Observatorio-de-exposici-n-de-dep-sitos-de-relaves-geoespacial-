# Databricks notebook source
# MAGIC %md
# MAGIC # Smoke test: relaves-exposicion-cl en Databricks Free Edition
# MAGIC
# MAGIC Ejecutar las celdas en orden sobre **Serverless**. Al final hay una tabla PASS/FAIL; pegarla de vuelta en el chat.

# COMMAND ----------

# MAGIC %pip install geopandas rasterio rasterstats h3 pyarrow requests scikit-learn scipy

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

RESULTS: list[tuple[str, str, str]] = []


def check(name: str, fn) -> None:
    try:
        detail = fn()
        RESULTS.append((name, "PASS", str(detail)[:150]))
    except Exception as exc:
        RESULTS.append((name, "FAIL", f"{type(exc).__name__}: {str(exc)[:140]}"))
    print(RESULTS[-1])


# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Acceso saliente a las fuentes (riesgo 1)

# COMMAND ----------

import requests

FEATURESERVER = "https://geoide.minvu.cl/server2/rest/services/INFORMACION_EXTERNA/Relaves_Sernageomin/FeatureServer/0"
SOURCES = {
    "net: sernageomin featureserver": f"{FEATURESERVER}/query?where=1%3D1&returnCountOnly=true&f=json",
    "net: usgs": "https://earthquake.usgs.gov/fdsnws/event/1/count?format=geojson&minmagnitude=6&starttime=2025-01-01",
    "net: worldpop": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/CHL/v1/100m/constrained/chl_pop_2025_CN_100m_R2025A_v1.tif",
    "net: hydrosheds": "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_sa_shp.zip",
    "net: cochilco": "https://www.cochilco.cl/web/download/1036/2026/16850/base-de-datos-anuario-de-estadisticas-cochilco-2000-2025.xlsx",
    "net: pypi": "https://pypi.org/simple/h3/",
    "net: generativelanguage (gemini)": "https://generativelanguage.googleapis.com/",
}


def probe(url: str) -> str:
    with requests.get(url, stream=True, timeout=20, headers={"Range": "bytes=0-1023"}) as response:
        return f"HTTP {response.status_code}, {response.headers.get('content-type', '?')}"


for label, url in SOURCES.items():
    check(label, lambda url=url: probe(url))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Librerías geoespaciales (riesgo 2)

# COMMAND ----------

import numpy as np


def versions() -> str:
    import geopandas
    import h3
    import rasterio
    import rasterstats
    import sklearn

    return f"geopandas {geopandas.__version__}, rasterio {rasterio.__version__}, rasterstats {rasterstats.__version__}, h3 {h3.__version__}, sklearn {sklearn.__version__}"


def h3_python() -> str:
    import h3

    cell = h3.latlng_to_cell(-30.0, -69.0, 7)
    assert h3.get_resolution(cell) == 7
    return cell


def raster_zonal() -> str:
    import geopandas as gpd
    import rasterio
    from rasterio.transform import from_origin
    from rasterstats import zonal_stats
    from shapely.geometry import Point

    path = "/tmp/synthetic.tif"
    data = np.ones((100, 100), dtype="float32")
    transform = from_origin(-69.05, -29.95, 0.001, 0.001)
    with rasterio.open(path, "w", driver="GTiff", height=100, width=100, count=1, dtype="float32", crs="EPSG:4326", transform=transform, nodata=-99999) as dst:
        dst.write(data, 1)
    point = gpd.GeoDataFrame(geometry=[Point(-69.0, -30.0)], crs="EPSG:4326").to_crs("EPSG:32719")
    buffer_4326 = point.buffer(1000).to_crs("EPSG:4326")
    stats = zonal_stats(buffer_4326.geometry.tolist(), path, stats="sum", nodata=-99999)
    return f"sum={stats[0]['sum']}"


def sjoin_nearest() -> str:
    import geopandas as gpd
    from shapely.geometry import LineString, Point

    point = gpd.GeoDataFrame({"deposit_id": ["x"]}, geometry=[Point(-69.0, -30.0)], crs="EPSG:4326").to_crs("EPSG:32719")
    river = gpd.GeoDataFrame(geometry=[LineString([(-68.99, -31.0), (-68.99, -29.0)])], crs="EPSG:4326").to_crs("EPSG:32719")
    joined = gpd.sjoin_nearest(point, river, distance_col="distance_m")
    return f"distance_m={joined['distance_m'].iloc[0]:.0f} (esperado ~964)"


def hdbscan() -> str:
    from sklearn.cluster import HDBSCAN

    rng = np.random.default_rng(20261127)
    coords = np.radians(np.vstack([rng.normal([-30, -70], 0.1, (20, 2)), rng.normal([-33, -71], 0.1, (20, 2))]))
    labels = HDBSCAN(min_cluster_size=5, metric="haversine").fit_predict(coords)
    return f"clusters={sorted(set(labels))}"


check("lib: versiones", versions)
check("lib: h3 python", h3_python)
check("lib: raster + rasterstats + buffer UTM", raster_zonal)
check("lib: geopandas sjoin_nearest", sjoin_nearest)
check("lib: sklearn HDBSCAN haversine", hdbscan)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Funciones geoespaciales nativas de Spark SQL

# COMMAND ----------

check("sql: h3_longlatash3", lambda: spark.sql("SELECT h3_longlatash3(-69.0, -30.0, 7) AS cell").first()["cell"])
check("sql: st_point + st_distance", lambda: spark.sql("SELECT st_distance(st_point(-69.0, -30.0), st_point(-68.99, -30.0)) AS d").first()["d"])
check("sql: st_distancesphere", lambda: spark.sql("SELECT st_distancesphere(st_point(-69.0, -30.0), st_point(-68.99, -30.0)) AS d").first()["d"])
check("sql: st_buffer", lambda: spark.sql("SELECT st_astext(st_buffer(st_point(-69.0, -30.0), 0.01)) AS g").first()["g"][:60])
check("sql: median / percentile_approx", lambda: spark.sql("SELECT median(v) AS m FROM VALUES (1.0),(2.0),(10.0) AS t(v)").first()["m"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Unity Catalog: schema, Volume, Delta, MERGE

# COMMAND ----------

CATALOG = spark.sql("SELECT current_catalog() AS c").first()["c"]
SCHEMA = "relaves_smoke"
print("catalog actual:", CATALOG)

check("uc: create schema", lambda: spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}") and "ok")
check("uc: create volume", lambda: spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.raw") and "ok")


def volume_roundtrip() -> str:
    path = f"/Volumes/{CATALOG}/{SCHEMA}/raw/ping.txt"
    with open(path, "w") as handle:
        handle.write("ok")
    with open(path) as handle:
        return handle.read()


def delta_and_merge() -> str:
    import pandas as pd

    table = f"{CATALOG}.{SCHEMA}.deposits"
    spark.createDataFrame(pd.DataFrame({"deposit_id": ["0374-7C", "0694-5C"], "state": ["INACTIVO", "ABANDONADO"]})).write.mode("overwrite").saveAsTable(table)
    spark.sql(f"MERGE INTO {table} t USING (SELECT '0374-7C' AS deposit_id, 'ACTIVO' AS state) s ON t.deposit_id = s.deposit_id WHEN MATCHED THEN UPDATE SET t.state = s.state")
    return spark.sql(f"SELECT state FROM {table} WHERE deposit_id = '0374-7C'").first()["state"]


check("uc: volume write/read", volume_roundtrip)
check("uc: delta table + MERGE", delta_and_merge)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Opcionales: Foundation Model API y Lakeflow

# COMMAND ----------


def foundation_model() -> str:
    from databricks.sdk import WorkspaceClient

    client = WorkspaceClient()
    names = [endpoint.name for endpoint in client.serving_endpoints.list()]
    return f"{len(names)} endpoints, p. ej. {names[:3]}"


check("opt: serving endpoints visibles", foundation_model)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Resultado final

# COMMAND ----------

import pandas as pd

summary = pd.DataFrame(RESULTS, columns=["check", "status", "detail"])
pd.set_option("display.max_colwidth", 150)
pd.set_option("display.width", 250)
print(summary.to_string(index=False))
print(f"\nPASS {int((summary.status == 'PASS').sum())} / {len(summary)}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Limpieza (opcional)

# COMMAND ----------

# spark.sql(f"DROP SCHEMA IF EXISTS {CATALOG}.{SCHEMA} CASCADE")
