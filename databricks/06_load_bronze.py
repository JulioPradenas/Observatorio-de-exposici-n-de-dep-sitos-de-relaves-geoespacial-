# Databricks notebook source
# MAGIC %md
# MAGIC # Carga bronze a Delta (Task 6)
# MAGIC Crea schemas y Volume, escribe `catastro_relaves`, `features_geo` y `cochilco_produccion` en `relaves_bronze` y las semillas en `relaves_silver`.

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

from pyspark.sql import SparkSession

from relaves.load.delta import bronze_frames, ensure_schemas, load_seeds, table_id, write_table

spark = SparkSession.builder.getOrCreate()
ensure_schemas(spark)
loaded = {write_table(spark, frame, table_id("bronze", name)): len(frame) for name, frame in bronze_frames().items()}
loaded.update({table: spark.table(table).count() for table in load_seeds(spark)})

# COMMAND ----------

counts = {table: spark.table(table).count() for table in loaded}
dbutils.notebook.exit(json.dumps({"written": loaded, "counted_in_delta": counts}, indent=2))
