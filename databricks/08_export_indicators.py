# Databricks notebook source
# MAGIC %md
# MAGIC # Exporta `gold_exposure_indicators` y la cuarentena al Volume (snapshot parquet)

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

from pyspark.sql import SparkSession

from relaves.config import PATHS

spark = SparkSession.builder.getOrCreate()
PATHS["snapshot"].mkdir(parents=True, exist_ok=True)
exported = {}
for name, table in {
    "indicators": "workspace.relaves_gold.gold_exposure_indicators",
    "quarantine": "workspace.relaves_silver.quarantine_catastro",
}.items():
    frame = spark.table(table).toPandas()
    frame.attrs.clear()  # Spark Connect deja PlanMetrics en attrs y to_parquet no puede serializarlo
    frame.to_parquet(PATHS["snapshot"] / f"{name}.parquet")
    exported[name] = len(frame)
dbutils.notebook.exit(json.dumps(exported))
