import json
import zipfile

import geopandas as gpd
import pandas as pd
import pytest
import responses
from shapely.geometry import LineString

from relaves.ingest import auxiliary
from relaves.ingest.auxiliary import download, fetch_usgs_events, prepare_rivers, read_cochilco


@responses.activate
def test_download_skips_when_sha_matches(tmp_path):
    url = "https://example.test/data/file.bin"
    responses.add(responses.GET, url, body=b"hello", status=200)
    first = download("sample", url, tmp_path)
    second = download("sample", url, tmp_path)
    assert first == second == tmp_path / "file.bin"
    assert len(responses.calls) == 1
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert manifest["sample"]["bytes"] == 5
    assert len(manifest["sample"]["sha256"]) == 64
    assert manifest["sample"]["url"] == url


@responses.activate
def test_download_refetches_when_file_changed(tmp_path):
    url = "https://example.test/data/file.bin"
    responses.add(responses.GET, url, body=b"hello", status=200)
    path = download("sample", url, tmp_path)
    path.write_bytes(b"corrupted")
    download("sample", url, tmp_path)
    assert len(responses.calls) == 2
    assert path.read_bytes() == b"hello"


@responses.activate
def test_usgs_parser():
    payload = {
        "features": [
            {"id": "us1", "properties": {"time": 1_700_000_000_000, "mag": 6.4}, "geometry": {"coordinates": [-71.5, -33.2, 25.0]}},
            {"id": "us2", "properties": {"time": 1_600_000_000_000, "mag": 7.1}, "geometry": {"coordinates": [-70.1, -20.3, 100.5]}},
        ]
    }
    responses.add(responses.GET, auxiliary.USGS_URL, json=payload)
    gdf = fetch_usgs_events(min_magnitude=6.0, start="1960-01-01")
    assert list(gdf.columns) == ["event_id", "time_utc", "magnitude", "depth_km", "geometry"]
    assert str(gdf.time_utc.dt.tz) == "UTC"
    assert gdf.crs.to_epsg() == 4326
    assert gdf.loc[0, "event_id"] == "us1"
    assert gdf.loc[1, "depth_km"] == 100.5
    query = responses.calls[0].request.params
    assert query["minmagnitude"] == "6.0"
    assert query["starttime"] == "1960-01-01"


def test_prepare_rivers_clips_bbox(tmp_path, monkeypatch):
    monkeypatch.setitem(auxiliary.PATHS, "interim", tmp_path / "interim")
    lines = gpd.GeoDataFrame(
        {"HYRIV_ID": [1, 2, 3], "ORD_STRA": [1, 2, 3], "DIS_AV_CMS": [0.1, 0.2, 0.3], "OTHER": ["a", "b", "c"]},
        geometry=[LineString([(-70, -30), (-70, -31)]), LineString([(-69, -25), (-69, -26)]), LineString([(10, 10), (11, 11)])],
        crs="EPSG:4326",
    )
    shp_dir = tmp_path / "shp"
    shp_dir.mkdir()
    lines.to_file(shp_dir / "HydroRIVERS.shp")
    zip_path = tmp_path / "rivers.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        for file in shp_dir.iterdir():
            archive.write(file, file.name)
    out = prepare_rivers(zip_path)
    result = gpd.read_parquet(out)
    assert out == tmp_path / "interim" / "rivers_chile.parquet"
    assert sorted(result.HYRIV_ID) == [1, 2]
    assert list(result.columns) == ["HYRIV_ID", "ORD_STRA", "DIS_AV_CMS", "geometry"]


def test_read_cochilco_long_format(tmp_path):
    rows = [
        ["COMISIÓN CHILENA DEL COBRE", None, None],
        ["TABLA / TABLE 2.3", None, None],
        ["PRODUCCIÓN CHILENA DE COBRE POR FAENA", None, None],
        ["Chilean Copper Production", None, None],
        ["(Miles de TM de cobre fino)", None, None],
        ["Volver al índice", None, None],
        [None, 2024.0, 2025.0],
        ["CODELCO (1)", 1328.5, 1307.2],
        ["División El Teniente", 355.7, None],
        [None, None, None],
        ["TOTAL PRODUCCIÓN / TOTAL PRODUCTION", 5000.0, 5100.0],
        ["(1) nota al pie", None, None],
    ]
    path = tmp_path / "anuario.xlsx"
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame(rows).to_excel(writer, sheet_name="Tabla 2.3", header=False, index=False)
    df = read_cochilco(path)
    assert list(df.columns) == ["year", "company", "mine", "product", "value", "unit"]
    assert set(df["product"]) == {"cobre"}
    assert set(df["unit"]) == {"kt Cu fino"}
    assert "TOTAL PRODUCCIÓN / TOTAL PRODUCTION" not in set(df["mine"])
    teniente = df[df["mine"] == "División El Teniente"]
    assert teniente["year"].tolist() == [2024]
    assert teniente["value"].tolist() == [355.7]
    assert df[df["mine"] == "CODELCO"]["value"].tolist() == [1328.5, 1307.2]


def test_read_cochilco_missing_sheet_raises(tmp_path):
    path = tmp_path / "bad.xlsx"
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame([[1]]).to_excel(writer, sheet_name="Otra", header=False, index=False)
    with pytest.raises(ValueError, match=r"Tabla 2\.3"):
        read_cochilco(path)


def test_prepare_rivers_handles_nested_zip_with_extra_files(tmp_path, monkeypatch):
    monkeypatch.setitem(auxiliary.PATHS, "interim", tmp_path / "interim")
    lines = gpd.GeoDataFrame(
        {"HYRIV_ID": [1], "ORD_STRA": [1], "DIS_AV_CMS": [0.1]},
        geometry=[LineString([(-70, -30), (-70, -31)])],
        crs="EPSG:4326",
    )
    shp_dir = tmp_path / "shp"
    shp_dir.mkdir()
    lines.to_file(shp_dir / "HydroRIVERS_v10_sa.shp")
    zip_path = tmp_path / "rivers.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("HydroRIVERS_TechDoc_v10.pdf", b"%PDF")
        for file in shp_dir.iterdir():
            archive.write(file, f"HydroRIVERS_v10_sa_shp/{file.name}")
    result = gpd.read_parquet(prepare_rivers(zip_path))
    assert result.HYRIV_ID.tolist() == [1]


def test_main_skips_hydrorivers_when_parquet_exists(tmp_path, monkeypatch):
    interim = tmp_path / "interim"
    interim.mkdir()
    (interim / "rivers_chile.parquet").write_bytes(b"prebuilt")
    downloaded: list[str] = []

    def fake_download(name, url, dest_dir):
        downloaded.append(name)
        return dest_dir / f"{name}.bin"

    monkeypatch.setitem(auxiliary.PATHS, "raw", tmp_path / "raw")
    monkeypatch.setitem(auxiliary.PATHS, "interim", interim)
    monkeypatch.setattr(auxiliary, "download", fake_download)
    monkeypatch.setattr(auxiliary, "fetch_usgs_events", lambda: gpd.GeoDataFrame({"event_id": []}, geometry=[], crs="EPSG:4326"))
    monkeypatch.setattr(auxiliary, "read_cochilco", lambda path: pd.DataFrame())
    auxiliary.main()
    assert "hydrorivers" not in downloaded
    assert {"worldpop", "cochilco"} <= set(downloaded)
