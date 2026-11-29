"""Fuentes auxiliares: WorldPop, HydroRIVERS, Cochilco y USGS."""

import hashlib
import json
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import geopandas as gpd
import pandas as pd
import requests

from relaves.config import CHILE_BBOX, DOWNLOADS, PATHS, USGS_URL

COCHILCO_SHEET = "Tabla 2.3"
COCHILCO_UNIT = "kt Cu fino"
RIVER_COLUMNS = ["HYRIV_ID", "ORD_STRA", "DIS_AV_CMS"]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(name: str, url: str, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / Path(urlparse(url).path).name
    manifest_path = dest_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    entry = manifest.get(name)
    if entry and entry["url"] == url and path.exists() and _sha256(path) == entry["sha256"]:
        return path

    with requests.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        with path.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1 << 20):
                handle.write(chunk)

    manifest[name] = {
        "url": url,
        "sha256": _sha256(path),
        "bytes": path.stat().st_size,
        "downloaded_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return path


def prepare_rivers(zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path) as archive:
        members = [name for name in archive.namelist() if name.lower().endswith(".shp")]
    if len(members) != 1:
        raise ValueError(f"expected exactly one .shp in {zip_path}, found {members}")
    rivers = gpd.read_file(f"zip://{zip_path}!{members[0]}", bbox=CHILE_BBOX)
    rivers = rivers[[*RIVER_COLUMNS, "geometry"]].to_crs("EPSG:4326")
    out = PATHS["interim"] / "rivers_chile.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    rivers.to_parquet(out)
    return out


def fetch_usgs_events(min_magnitude: float = 6.0, start: str = "1960-01-01") -> gpd.GeoDataFrame:
    min_lon, min_lat, max_lon, max_lat = CHILE_BBOX
    params = {
        "format": "geojson",
        "minlatitude": min_lat,
        "maxlatitude": max_lat,
        "minlongitude": min_lon,
        "maxlongitude": max_lon,
        "minmagnitude": min_magnitude,
        "starttime": start,
        "orderby": "time-asc",
    }
    response = requests.get(USGS_URL, params=params, timeout=120)
    response.raise_for_status()
    features = response.json()["features"]
    frame = pd.DataFrame(
        {
            "event_id": [f["id"] for f in features],
            "time_utc": pd.to_datetime([f["properties"]["time"] for f in features], unit="ms", utc=True),
            "magnitude": [f["properties"]["mag"] for f in features],
            "depth_km": [f["geometry"]["coordinates"][2] for f in features],
        }
    )
    points = gpd.points_from_xy([f["geometry"]["coordinates"][0] for f in features], [f["geometry"]["coordinates"][1] for f in features])
    return gpd.GeoDataFrame(frame, geometry=points, crs="EPSG:4326")


def read_cochilco(xlsx_path: Path) -> pd.DataFrame:
    if COCHILCO_SHEET not in pd.ExcelFile(xlsx_path).sheet_names:
        raise ValueError(f"sheet {COCHILCO_SHEET!r} not found in {xlsx_path}")
    raw = pd.read_excel(xlsx_path, sheet_name=COCHILCO_SHEET, header=None)

    header_row = next(i for i, row in raw.iterrows() if pd.isna(row.iloc[0]) and pd.to_numeric(row.iloc[1:], errors="coerce").notna().any())
    years = pd.to_numeric(raw.iloc[header_row, 1:], errors="coerce")
    body = raw.iloc[header_row + 1 :]
    stop = body[0].astype(str).str.upper().str.startswith("TOTAL").idxmax()
    body = body.loc[: stop - 1].dropna(subset=[0])

    records = []
    for _, row in body.iterrows():
        label = re.sub(r"\s*\(\d+\)\s*$", "", str(row.iloc[0])).strip()
        for column, year in years.dropna().items():
            value = row[column]
            if pd.notna(value):
                records.append((int(year), label, label, "cobre", float(value), COCHILCO_UNIT))
    return pd.DataFrame(records, columns=["year", "company", "mine", "product", "value", "unit"])


def main() -> None:
    raw_dir = PATHS["raw"]
    rivers_path = PATHS["interim"] / "rivers_chile.parquet"
    skip_rivers = rivers_path.exists()
    paths = {name: download(name, url, raw_dir / name) for name, url in DOWNLOADS.items() if not (skip_rivers and name == "hydrorivers")}
    rivers = rivers_path if skip_rivers else prepare_rivers(paths["hydrorivers"])
    events = fetch_usgs_events()
    usgs_path = PATHS["interim"] / "usgs_events.parquet"
    events.to_parquet(usgs_path)
    cochilco_rows = len(read_cochilco(paths["cochilco"]))
    print(f"downloads: {[p.name for p in paths.values()]}")
    print(f"rivers: {rivers}")
    print(f"usgs: {len(events)} events -> {usgs_path}")
    print(f"cochilco: {cochilco_rows} rows")


if __name__ == "__main__":
    main()
