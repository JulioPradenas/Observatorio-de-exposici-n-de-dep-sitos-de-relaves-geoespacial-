from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point

from relaves.config import METRIC_CRS
from relaves.features.geo import (
    build_features,
    distance_to_nearest_river,
    h3_cell,
    population_within,
    quakes_within,
)

PIXEL = 0.001
NODATA = -99999.0


def _points(*lon_lat: tuple[float, float]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame({"ID": [f"p{i}" for i in range(len(lon_lat))]}, geometry=[Point(x, y) for x, y in lon_lat], crs="EPSG:4326")


def _write_raster(path: Path, value: float, size: int = 100, lon0: float = -69.05, lat0: float = -29.95) -> Path:
    data = np.full((size, size), value, dtype="float32")
    profile = {
        "driver": "GTiff", "height": size, "width": size, "count": 1, "dtype": "float32",
        "crs": "EPSG:4326", "transform": from_origin(lon0, lat0, PIXEL, PIXEL), "nodata": NODATA,
    }  # fmt: skip
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data, 1)
    return path


def _expected_pixels_in_buffer(point: gpd.GeoDataFrame, radius_m: float) -> int:
    lon0, lat0, size = -69.05, -29.95, 100
    buffer_4326 = point.to_crs(METRIC_CRS).buffer(radius_m).to_crs("EPSG:4326").iloc[0]
    lons = lon0 + (np.arange(size) + 0.5) * PIXEL
    lats = lat0 - (np.arange(size) + 0.5) * PIXEL
    return sum(buffer_4326.contains(Point(lon, lat)) for lon in lons for lat in lats)


def test_population_uniform_raster(tmp_path):
    raster = _write_raster(tmp_path / "pop.tif", 1.0)
    point = _points((-69.0, -30.0))
    result = population_within(point, raster, 1000)
    expected = _expected_pixels_in_buffer(point, 1000)
    assert expected > 100
    assert result.iloc[0] == pytest.approx(expected, rel=0.10)


def test_population_over_nodata_is_zero(tmp_path):
    raster = _write_raster(tmp_path / "pop.tif", NODATA)
    result = population_within(_points((-69.0, -30.0)), raster, 1000)
    assert result.notna().all()
    assert result.iloc[0] == 0.0


def test_population_outside_raster_is_zero(tmp_path):
    raster = _write_raster(tmp_path / "pop.tif", 1.0)
    result = population_within(_points((-60.0, -10.0)), raster, 1000)
    assert result.notna().all()
    assert result.iloc[0] == 0.0


def test_population_keeps_index(tmp_path):
    raster = _write_raster(tmp_path / "pop.tif", 1.0)
    points = _points((-69.0, -30.0), (-69.02, -30.02))
    points.index = [10, 20]
    assert population_within(points, raster, 500).index.tolist() == [10, 20]


def test_river_distance_known_line():
    points = _points((-69.0, -30.0))
    rivers = gpd.GeoDataFrame(geometry=[LineString([(-68.99, -31.0), (-68.99, -29.0)])], crs="EPSG:4326")
    assert distance_to_nearest_river(points, rivers).iloc[0] == pytest.approx(964, abs=5)


def test_river_distance_picks_nearest_of_several():
    points = _points((-69.0, -30.0))
    rivers = gpd.GeoDataFrame(
        geometry=[LineString([(-68.99, -31.0), (-68.99, -29.0)]), LineString([(-68.5, -31.0), (-68.5, -29.0)])], crs="EPSG:4326"
    )
    result = distance_to_nearest_river(points, rivers)
    assert len(result) == 1
    assert result.iloc[0] == pytest.approx(964, abs=5)


def test_h3_resolution():
    cells = h3_cell(_points((-69.0, -30.0), (-70.5, -33.4)))
    assert all(h3.get_resolution(cell) == 7 for cell in cells)
    assert cells.iloc[0] == h3.latlng_to_cell(-30.0, -69.0, 7)


def _events(*rows: tuple[float, float, float]) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"event_id": [f"e{i}" for i in range(len(rows))], "time_utc": datetime(2010, 2, 27, tzinfo=UTC), "magnitude": [r[2] for r in rows]},
        geometry=[Point(r[0], r[1]) for r in rows],
        crs="EPSG:4326",
    )


def test_quakes_within_counts_only_inside_radius():
    points = _points((-70.0, -33.0))
    events = _events((-70.0, -33.5, 7.0), (-70.0, -32.5, 6.5), (-70.0, -35.0, 8.0), (-70.0, -33.2, 5.0))
    # 0.5 deg of latitude is about 55 km; -35 is about 222 km away; magnitude 5.0 is below the threshold
    assert quakes_within(points, events).iloc[0] == 2


def test_quakes_within_returns_int_zero_when_none():
    result = quakes_within(_points((-70.0, -33.0)), _events((-60.0, -10.0, 7.0)))
    assert result.iloc[0] == 0
    assert pd.api.types.is_integer_dtype(result)


def test_build_features_columns_and_no_nulls(tmp_path):
    raster = _write_raster(tmp_path / "pop.tif", 2.0)
    catastro = _points((-69.0, -30.0), (-69.03, -30.03)).rename(columns={"ID": "ID"})
    rivers = gpd.GeoDataFrame(geometry=[LineString([(-68.99, -31.0), (-68.99, -29.0)])], crs="EPSG:4326")
    features = build_features(catastro, rivers, raster, _events((-70.0, -30.5, 7.0)))
    assert list(features.columns) == [
        "deposit_id", "pop_2km", "pop_5km", "pop_10km", "river_distance_m", "h3_r7", "quakes_m6_100km",
    ]  # fmt: skip
    assert len(features) == 2
    assert features.isna().sum().sum() == 0
    assert features["deposit_id"].tolist() == ["p0", "p1"]
    assert (features["pop_10km"] >= features["pop_5km"]).all()
    assert (features["pop_5km"] >= features["pop_2km"]).all()
