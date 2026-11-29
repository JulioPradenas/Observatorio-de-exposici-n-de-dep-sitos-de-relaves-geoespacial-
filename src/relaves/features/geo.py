"""Features geoespaciales por depósito: población en radio, distancia a ríos, celda H3 y sismos cercanos."""

from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import pandas as pd
import rasterio
from rasterstats import zonal_stats

from relaves.config import METRIC_CRS, PATHS

POPULATION_RADII_KM = (2, 5, 10)


def population_within(points: gpd.GeoDataFrame, raster_path: Path, radius_m: float) -> pd.Series:
    buffers = points.to_crs(METRIC_CRS).buffer(radius_m).to_crs("EPSG:4326")
    with rasterio.open(raster_path) as src:
        nodata = src.nodata
    stats = zonal_stats(list(buffers), str(raster_path), stats="sum", all_touched=False, nodata=nodata)
    return pd.Series([s["sum"] or 0.0 for s in stats], index=points.index, dtype="float64")


def distance_to_nearest_river(points: gpd.GeoDataFrame, rivers: gpd.GeoDataFrame) -> pd.Series:
    metric_points = points.to_crs(METRIC_CRS)[["geometry"]]
    metric_rivers = rivers.to_crs(METRIC_CRS)[["geometry"]]
    joined = gpd.sjoin_nearest(metric_points, metric_rivers, distance_col="river_distance_m")
    return joined.groupby(level=0)["river_distance_m"].min().reindex(points.index)


def h3_cell(points: gpd.GeoDataFrame, resolution: int = 7) -> pd.Series:
    return pd.Series([h3.latlng_to_cell(geom.y, geom.x, resolution) for geom in points.geometry], index=points.index, dtype="string")


def quakes_within(points: gpd.GeoDataFrame, events: gpd.GeoDataFrame, radius_m: float = 100_000, min_magnitude: float = 6.0) -> pd.Series:
    strong = events.loc[events["magnitude"] >= min_magnitude].to_crs(METRIC_CRS)
    point_xy = points.to_crs(METRIC_CRS).geometry
    delta_x = point_xy.x.to_numpy()[:, None] - strong.geometry.x.to_numpy()[None, :]
    delta_y = point_xy.y.to_numpy()[:, None] - strong.geometry.y.to_numpy()[None, :]
    counts = (np.hypot(delta_x, delta_y) <= radius_m).sum(axis=1)
    return pd.Series(counts, index=points.index, dtype="int64")


def build_features(catastro: gpd.GeoDataFrame, rivers: gpd.GeoDataFrame, raster_path: Path, events: gpd.GeoDataFrame) -> pd.DataFrame:
    features = pd.DataFrame({"deposit_id": catastro["ID"].astype(str)}, index=catastro.index)
    for radius_km in POPULATION_RADII_KM:
        features[f"pop_{radius_km}km"] = population_within(catastro, raster_path, radius_km * 1000)
    features["river_distance_m"] = distance_to_nearest_river(catastro, rivers)
    features["h3_r7"] = h3_cell(catastro, resolution=7)
    features["quakes_m6_100km"] = quakes_within(catastro, events)
    return features.reset_index(drop=True)


def main() -> None:
    catastro_path = sorted((PATHS["raw"] / "catastro").glob("run_date=*/catastro.parquet"))[-1]
    raster_path = next((PATHS["raw"] / "worldpop").glob("*.tif"))
    catastro = gpd.read_parquet(catastro_path)
    rivers = gpd.read_parquet(PATHS["interim"] / "rivers_chile.parquet")
    events = gpd.read_parquet(PATHS["interim"] / "usgs_events.parquet")
    features = build_features(catastro, rivers, raster_path, events)
    out = PATHS["interim"] / "features_geo.parquet"
    features.to_parquet(out)
    print(f"{len(features)} rows -> {out}")
    print(f"nulls: {int(features.isna().sum().sum())}")
    print(features.describe().round(1).to_string())


if __name__ == "__main__":
    main()
