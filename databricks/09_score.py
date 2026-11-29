# Databricks notebook source
# MAGIC %md
# MAGIC # Scoring: índice base, Monte Carlo, sensibilidad y casos de control (Task 11)
# MAGIC Lee `gold_exposure_indicators`, escribe 4 tablas gold y el snapshot parquet en el Volume.

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

from pyspark.sql import SparkSession

from relaves.config import PATHS
from relaves.index.run import export_snapshot, run_scoring
from relaves.load.delta import table_id, write_table

spark = SparkSession.builder.getOrCreate()
indicators = spark.table("workspace.relaves_gold.gold_exposure_indicators").toPandas()
indicators.attrs.clear()
quarantine = spark.table("workspace.relaves_silver.quarantine_catastro").toPandas()
quarantine.attrs.clear()

results = run_scoring(indicators)
written = {write_table(spark, frame, table_id("gold", name)): len(frame) for name, frame in results.items()}
snapshot = [path.name for path in export_snapshot(indicators, quarantine, results, PATHS["snapshot"])]
dbutils.notebook.exit(json.dumps({"gold_tables": written, "snapshot": snapshot}, indent=1))
