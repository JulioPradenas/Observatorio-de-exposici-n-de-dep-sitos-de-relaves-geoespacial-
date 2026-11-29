import re
from pathlib import Path

import pytest
import sqlglot

PIPELINE_DIR = Path(__file__).resolve().parents[2] / "databricks" / "pipelines"
SQL_FILES = sorted(PIPELINE_DIR.glob("*.sql"))
STATEMENT = re.compile(
    r"CREATE OR REFRESH MATERIALIZED VIEW\s+(?P<name>[\w.]+)(?P<head>.*?)^AS$(?P<body>.*?)(?=^-- COMMAND|\Z)",
    re.S | re.M,
)
GOLD_REQUIRED = ("deposit_id", "seismic_ao_g", "pop_5km", "river_distance_m", "magnitude_t", "state_score")


def _statements() -> list[tuple[str, str, str]]:
    return [(m["name"], m["head"], m["body"]) for path in SQL_FILES for m in STATEMENT.finditer(path.read_text())]


def test_files_are_databricks_sql_notebooks():
    assert SQL_FILES
    assert all(path.read_text().startswith("-- Databricks notebook source") for path in SQL_FILES)


@pytest.mark.parametrize(("name", "head", "body"), _statements(), ids=[name for name, _, _ in _statements()])
def test_select_parses_in_databricks_dialect(name, head, body):
    assert sqlglot.parse_one(body, read="databricks") is not None


def test_expected_datasets_declared():
    names = {name for name, _, _ in _statements()}
    assert names >= {
        "workspace.relaves_silver.catastro_clean",
        "workspace.relaves_silver.stg_catastro",
        "workspace.relaves_silver.quarantine_catastro",
        "workspace.relaves_silver.dim_company",
        "workspace.relaves_silver.int_cochilco_match",
        "workspace.relaves_gold.gold_exposure_indicators",
        "workspace.relaves_gold.gold_cochilco_match_rate",
        "workspace.relaves_gold.qa_checks",
    }


def test_gold_indicators_have_expectations():
    head = next(head for name, head, _ in _statements() if name.endswith("gold_exposure_indicators"))
    for column in GOLD_REQUIRED:
        assert re.search(rf"EXPECT \(.*\b{column}\b.* IS NOT NULL\)", head), column
    assert head.count("FAIL UPDATE") >= len(GOLD_REQUIRED)


def test_no_dbt_jinja_and_no_dml():
    for path in SQL_FILES:
        text = path.read_text()
        assert "{{" not in text
        assert not re.search(r"^\s*(INSERT|UPDATE|DELETE|MERGE)\b", text, re.M | re.I)
