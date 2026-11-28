# Databricks notebook source
# MAGIC %md
# MAGIC # Validación del pipeline silver/gold (Task 7, step 4)

# COMMAND ----------

import json

from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()


def rows(query: str) -> list[dict]:
    return [row.asDict() for row in spark.sql(query).collect()]


report = {
    "quarantine_by_reason": rows("SELECT exclusion_reason, COUNT(*) AS n FROM workspace.relaves_silver.quarantine_catastro GROUP BY 1 ORDER BY 1"),
    "counts": rows("SELECT * FROM workspace.relaves_gold.qa_checks")[0],
    "state_counts": rows("SELECT state, COUNT(*) AS n FROM workspace.relaves_gold.gold_exposure_indicators GROUP BY 1 ORDER BY 1"),
    "magnitude_imputed": rows("SELECT magnitude_imputed, COUNT(*) AS n FROM workspace.relaves_gold.gold_exposure_indicators GROUP BY 1"),
    "seismic": rows("SELECT seismic_zone, seismic_ao_g, COUNT(*) AS n FROM workspace.relaves_gold.gold_exposure_indicators GROUP BY 1, 2 ORDER BY 1"),
    "match_rate": rows("SELECT * FROM workspace.relaves_gold.gold_cochilco_match_rate")[0],
    "null_counts": rows(
        "SELECT SUM(CAST(company_name IS NULL AS INT)) AS company_name, SUM(CAST(company_rut IS NULL AS INT)) AS company_rut, "
        "SUM(CAST(deposit_type IS NULL AS INT)) AS deposit_type, SUM(CAST(construction_method IS NULL AS INT)) AS construction_method "
        "FROM workspace.relaves_gold.gold_exposure_indicators"
    )[0],
    "control_cases": rows(
        "SELECT deposit_id, comuna, state, seismic_zone, pop_5km, river_distance_m, magnitude_t, magnitude_imputed "
        "FROM workspace.relaves_gold.gold_exposure_indicators WHERE deposit_id IN ('0374-7C', '0694-5C', '0695-5C', '0696-5C') ORDER BY 1"
    ),
}
dbutils.notebook.exit(json.dumps(report, indent=1, default=str))
