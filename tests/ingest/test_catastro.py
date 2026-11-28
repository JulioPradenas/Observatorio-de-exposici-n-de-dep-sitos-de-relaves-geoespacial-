from datetime import date

import pytest
import responses

from relaves.config import CATASTRO_FIELDS, FEATURESERVER_URL
from relaves.ingest import catastro
from relaves.ingest.catastro import fetch_catastro, write_raw_catastro

QUERY_URL = f"{FEATURESERVER_URL}/query"


def make_feature(oid: int, drop: str | None = None) -> dict:
    attrs = {name: None for name in CATASTRO_FIELDS}
    attrs.update(
        {"OBJECTID": oid, "ID": f"{oid:04d}-1N", "LATITUD": -30.0 - oid / 100, "LONGITUD": -70.0 - oid / 100, "ESTADO_INS": "ACTIVO"}
    )
    if drop:
        del attrs[drop]
    return {"attributes": attrs, "geometry": {"x": attrs["LONGITUD"], "y": attrs["LATITUD"]}}


def add_count(n: int) -> None:
    responses.add(
        responses.GET,
        QUERY_URL,
        json={"count": n},
        match=[responses.matchers.query_param_matcher({"where": "1=1", "returnCountOnly": "true", "f": "json"})],
    )


def add_page(features: list[dict], more: bool, offset: int) -> None:
    responses.add(
        responses.GET,
        QUERY_URL,
        json={"features": features, "exceededTransferLimit": more},
        match=[
            responses.matchers.query_param_matcher(
                {
                    "where": "1=1",
                    "outFields": "*",
                    "outSR": "4326",
                    "orderByFields": "OBJECTID",
                    "resultOffset": str(offset),
                    "resultRecordCount": "2",
                    "f": "json",
                }
            )
        ],
    )


@responses.activate
def test_paginates_until_no_transfer_limit():
    add_count(3)
    add_page([make_feature(1), make_feature(2)], True, 0)
    add_page([make_feature(3)], False, 2)
    gdf = fetch_catastro(page_size=2)
    assert len(gdf) == 3
    assert gdf.crs.to_epsg() == 4326
    assert {"geometry", *CATASTRO_FIELDS} <= set(gdf.columns)


@responses.activate
def test_count_mismatch_raises():
    add_count(5)
    add_page([make_feature(1), make_feature(2)], True, 0)
    add_page([make_feature(3)], False, 2)
    with pytest.raises(ValueError, match="expected 5"):
        fetch_catastro(page_size=2)


@responses.activate
def test_missing_fields_raises():
    add_count(1)
    responses.add(
        responses.GET,
        QUERY_URL,
        json={"features": [make_feature(1, drop="TONELAJE_A")], "exceededTransferLimit": False},
        match=[
            responses.matchers.query_param_matcher(
                {
                    "where": "1=1",
                    "outFields": "*",
                    "outSR": "4326",
                    "orderByFields": "OBJECTID",
                    "resultOffset": "0",
                    "resultRecordCount": "2",
                    "f": "json",
                }
            )
        ],
    )
    with pytest.raises(ValueError, match="TONELAJE_A"):
        fetch_catastro(page_size=2)


@responses.activate
def test_geometry_matches_lat_lon():
    add_count(2)
    add_page([make_feature(1), make_feature(2)], False, 0)
    gdf = fetch_catastro(page_size=2)
    assert abs(gdf.geometry.y - gdf.LATITUD).max() < 1e-5
    assert abs(gdf.geometry.x - gdf.LONGITUD).max() < 1e-5


@responses.activate
def test_write_raw_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setitem(catastro.PATHS, "raw", tmp_path)
    add_count(1)
    add_page([make_feature(1)], False, 0)
    gdf = fetch_catastro(page_size=2)
    first = write_raw_catastro(gdf, date(2026, 11, 28))
    second = write_raw_catastro(gdf, date(2026, 11, 28))
    assert first == second == tmp_path / "catastro" / "run_date=2026-11-28" / "catastro.parquet"
    assert len(list((tmp_path / "catastro").rglob("*.parquet"))) == 1
