"""Extractor del Catastro de Relaves Sernageomin 2025 (FeatureServer GeoIDE MINVU)."""

from datetime import date
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from shapely.geometry import Point
from urllib3.util.retry import Retry

from relaves.config import CATASTRO_FIELDS, FEATURESERVER_URL, PATHS

QUERY_URL = f"{FEATURESERVER_URL}/query"


def _session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def _get(session: requests.Session, params: dict) -> dict:
    response = session.get(QUERY_URL, params=params, timeout=60)
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise RuntimeError(f"FeatureServer error: {payload['error']}")
    return payload


def fetch_catastro(page_size: int = 2000) -> gpd.GeoDataFrame:
    session = _session()
    expected = _get(session, {"where": "1=1", "returnCountOnly": "true", "f": "json"})["count"]

    rows: list[dict] = []
    offset = 0
    while True:
        payload = _get(
            session,
            {
                "where": "1=1",
                "outFields": "*",
                "outSR": "4326",
                "orderByFields": "OBJECTID",
                "resultOffset": str(offset),
                "resultRecordCount": str(page_size),
                "f": "json",
            },
        )
        features = payload["features"]
        for feature in features:
            missing = [name for name in CATASTRO_FIELDS if name not in feature["attributes"]]
            if missing:
                raise ValueError(f"FeatureServer schema changed, missing fields: {missing}")
            geometry = feature.get("geometry")
            rows.append({**feature["attributes"], "geometry": Point(geometry["x"], geometry["y"]) if geometry else None})
        if not features or not payload.get("exceededTransferLimit"):
            break
        offset += len(features)

    if len(rows) != expected:
        raise ValueError(f"expected {expected} rows from FeatureServer, got {len(rows)}")

    frame = pd.DataFrame(rows, columns=[*CATASTRO_FIELDS, "geometry"])
    return gpd.GeoDataFrame(frame, geometry="geometry", crs="EPSG:4326")


def write_raw_catastro(gdf: gpd.GeoDataFrame, run_date: date) -> Path:
    path = PATHS["raw"] / "catastro" / f"run_date={run_date.isoformat()}" / "catastro.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_parquet(path)
    return path


def main() -> None:
    gdf = fetch_catastro()
    path = write_raw_catastro(gdf, date.today())
    print(f"{len(gdf)} rows -> {path}")


if __name__ == "__main__":
    main()
