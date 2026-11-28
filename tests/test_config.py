from pathlib import Path

from relaves.config import CATASTRO_FIELDS, CONTROL_CASES, DBX_SCHEMAS, PATHS, resolve_data_dir


def test_catastro_fields_count():
    assert len(CATASTRO_FIELDS) == 32
    assert "TONELAJE_A" in CATASTRO_FIELDS
    assert "ESTADO_INS" in CATASTRO_FIELDS


def test_control_cases_ids():
    assert set(CONTROL_CASES) == {"0374-7C", "0694-5C", "0695-5C", "0696-5C"}


def test_paths_under_data():
    for path in PATHS.values():
        assert "data" in path.parts


def test_paths_use_volume_when_in_databricks():
    data_dir = resolve_data_dir({"DATABRICKS_RUNTIME_VERSION": "17.0"})
    assert data_dir == Path("/Volumes/workspace/relaves_bronze/raw")


def test_paths_local_by_default():
    assert resolve_data_dir({}).parts[-1] == "data"
    assert "Volumes" not in resolve_data_dir({}).parts


def test_volume_catalog_is_configurable():
    data_dir = resolve_data_dir({"DATABRICKS_RUNTIME_VERSION": "17.0", "DBX_CATALOG": "relaves_demo"})
    assert data_dir.parts[:3] == ("/", "Volumes", "relaves_demo")


def test_dbx_schemas():
    assert DBX_SCHEMAS == {"bronze": "relaves_bronze", "silver": "relaves_silver", "gold": "relaves_gold"}
