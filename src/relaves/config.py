"""Constantes del proyecto: rutas, fuentes y parámetros fijados en el plan."""

import os
from collections.abc import Mapping
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DBX_SCHEMAS: dict[str, str] = {
    "bronze": "relaves_bronze",
    "silver": "relaves_silver",
    "gold": "relaves_gold",
}
DBX_CATALOG = os.environ.get("DBX_CATALOG", "workspace")
LLM_ENDPOINT = os.environ.get("LLM_ENDPOINT", "databricks-gpt-oss-120b")


def resolve_data_dir(env: Mapping[str, str] = os.environ) -> Path:
    """`data/` local, o el Volume de Unity Catalog cuando corre dentro de Databricks."""
    if "DATABRICKS_RUNTIME_VERSION" in env:
        return Path("/Volumes") / env.get("DBX_CATALOG", "workspace") / DBX_SCHEMAS["bronze"] / "raw"
    return PROJECT_ROOT / "data"


DATA_DIR = resolve_data_dir()

PATHS: dict[str, Path] = {
    "raw": DATA_DIR / "raw",
    "interim": DATA_DIR / "interim",
    "seeds": PROJECT_ROOT / "data" / "semillas",
    "snapshot": DATA_DIR / "snapshot",
}

FEATURESERVER_URL = "https://geoide.minvu.cl/server2/rest/services/INFORMACION_EXTERNA/Relaves_Sernageomin/FeatureServer/0"

# Esquema verificado contra el FeatureServer el 27-nov-2026.
CATASTRO_FIELDS: tuple[str, ...] = (
    "OBJECTID", "ID", "RUT_EMPRES", "NOMBRE_EMP", "NOMBRE_FAE", "NOMBRE_INS", "TIPO_DEPOS", "RECURSO",
    "TIPO_MINER", "CANTIDAD_M", "CUT_REG", "CUT_PROV", "CUT_COM", "REGION", "PROVINCIA", "COMUNA",
    "UTM_NORTE", "UTM_ESTE", "DATUM", "HUSO", "LATITUD", "LONGITUD", "ESTADO_INS", "METODO_CON",
    "VOL_ACTUAL", "RES_APRUEB", "RES_PDC_AP", "VOL_AUTORI", "TONELAJE_A", "TONELAJE_1", "FECHA_RES_", "FECHA_RES1",
)  # fmt: skip

DOWNLOADS: dict[str, str] = {
    "worldpop": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/CHL/v1/100m/constrained/chl_pop_2025_CN_100m_R2025A_v1.tif",
    "hydrorivers": "https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_sa_shp.zip",
    "cochilco": "https://www.cochilco.cl/web/download/1036/2026/16850/base-de-datos-anuario-de-estadisticas-cochilco-2000-2025.xlsx",
}

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"

# (minlon, minlat, maxlon, maxlat)
CHILE_BBOX: tuple[float, float, float, float] = (-76.0, -56.0, -66.0, -17.0)

METRIC_CRS = "EPSG:32719"
RANDOM_SEED = 20261127

CONTROL_CASES: dict[str, str] = {
    "0374-7C": "Las Palmas 2010",
    "0694-5C": "El Cobre 1965",
    "0695-5C": "El Cobre 1965",
    "0696-5C": "El Cobre 1965",
}
