# Databricks notebook source
# MAGIC %md
# MAGIC # Carga bronze a Delta (Task 6)
# MAGIC Crea schemas y Volume, escribe `catastro_relaves`, `features_geo` y `cochilco_produccion` en `relaves_bronze` y las semillas en `relaves_silver`.

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

from relaves.load.delta import bronze_frames, ensure_schemas, load_seeds, table_id, write_table

ensure_schemas(spark)
for name, frame in bronze_frames().items():
    print(f"{write_table(spark, frame, table_id('bronze', name))}: {len(frame)} rows")
print(load_seeds(spark))

# COMMAND ----------

display(spark.sql("SELECT COUNT(*) AS n FROM workspace.relaves_bronze.catastro_relaves"))
