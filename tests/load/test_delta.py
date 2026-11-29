import re
from pathlib import Path
from unittest.mock import MagicMock

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point

from relaves.config import PATHS
from relaves.load import delta
from relaves.load.delta import bronze_frames, ensure_schemas, load_seeds, table_id, write_table

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def raw_tree(tmp_path, monkeypatch):
    raw, interim = tmp_path / "raw", tmp_path / "interim"
    (raw / "catastro" / "run_date=2026-11-28").mkdir(parents=True)
    (raw / "cochilco").mkdir()
    interim.mkdir()
    gpd.GeoDataFrame(
        {"ID": ["0374-7C", "0694-5C"], "LATITUD": [-35.3, -32.7], "LONGITUD": [-71.8, -71.1]},
        geometry=[Point(-71.8, -35.3), Point(-71.1, -32.7)],
        crs="EPSG:4326",
    ).to_parquet(raw / "catastro" / "run_date=2026-11-28" / "catastro.parquet")
    pd.DataFrame({"deposit_id": ["0374-7C", "0694-5C"], "pop_5km": [151.4, 1654.6]}).to_parquet(interim / "features_geo.parquet")
    (raw / "cochilco" / "anuario.xlsx").write_bytes(b"")
    monkeypatch.setitem(PATHS, "raw", raw)
    monkeypatch.setitem(PATHS, "interim", interim)
    monkeypatch.setattr(delta, "read_cochilco", lambda path: pd.DataFrame({"year": [2024], "company": ["CODELCO"]}))
    return tmp_path


def test_bronze_frames_keys_and_wkt(raw_tree):
    frames = bronze_frames()
    assert set(frames) == {"catastro_relaves", "features_geo", "cochilco_produccion"}
    catastro = frames["catastro_relaves"]
    assert "geometry" not in catastro.columns
    assert catastro["geometry_wkt"].str.startswith("POINT").all()
    assert type(catastro) is pd.DataFrame
    assert len(frames["features_geo"]) == 2


def test_table_id_uses_configured_catalog():
    assert table_id("bronze", "catastro_relaves") == "workspace.relaves_bronze.catastro_relaves"
    assert table_id("silver", "state_scores") == "workspace.relaves_silver.state_scores"


def test_write_table_dry_run_does_not_touch_spark():
    spark = MagicMock()
    assert write_table(spark, pd.DataFrame({"a": [1]}), "workspace.relaves_bronze.x", dry_run=True) == "workspace.relaves_bronze.x"
    spark.createDataFrame.assert_not_called()


def test_write_table_overwrites():
    spark = MagicMock()
    result = write_table(spark, pd.DataFrame({"a": [1]}), "workspace.relaves_bronze.x")
    writer = spark.createDataFrame.return_value.write
    writer.mode.assert_called_once_with("overwrite")
    writer.mode.return_value.option.assert_called_once_with("overwriteSchema", "true")
    writer.mode.return_value.option.return_value.saveAsTable.assert_called_once_with("workspace.relaves_bronze.x")
    assert result == "workspace.relaves_bronze.x"


def test_write_table_converts_pandas_string_dtype():
    spark = MagicMock()
    write_table(spark, pd.DataFrame({"name": pd.array(["a", None], dtype="string"), "n": [1, 2]}), "workspace.relaves_bronze.x")
    sent = spark.createDataFrame.call_args.args[0]
    assert not any(isinstance(dtype, pd.StringDtype) for dtype in sent.dtypes)
    assert sent["name"].tolist()[0] == "a"


def test_ensure_schemas_creates_three_schemas_and_volume():
    spark = MagicMock()
    ensure_schemas(spark)
    statements = [call.args[0] for call in spark.sql.call_args_list]
    assert sum(s.startswith("CREATE SCHEMA IF NOT EXISTS") for s in statements) == 3
    assert any(s.startswith("CREATE VOLUME IF NOT EXISTS workspace.relaves_bronze.raw") for s in statements)


def test_load_seeds_writes_zones_and_state_scores():
    spark = MagicMock()
    written = load_seeds(spark)
    assert written == ["workspace.relaves_silver.nch433_zonas_comuna", "workspace.relaves_silver.state_scores"]
    sent_zones = spark.createDataFrame.call_args_list[0].args[0]
    assert len(sent_zones) == 70
    assert sent_zones["cut_comuna"].str.len().eq(5).all()


def test_no_secrets_or_gcp_in_repo():
    secret = re.compile(r"AIza[0-9A-Za-z_-]{20,}|dapi[0-9a-f]{20,}|BEGIN PRIVATE KEY")
    gcp = re.compile(r"google\.cloud|gs://|insert_rows")
    offenders = []
    for folder in ("src", "databricks"):
        for path in (REPO_ROOT / folder).rglob("*"):
            if path.suffix in {".py", ".sql", ".yml", ".yaml", ".txt", ".md"} and path.is_file():
                text = path.read_text()
                if secret.search(text) or gcp.search(text):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == []
