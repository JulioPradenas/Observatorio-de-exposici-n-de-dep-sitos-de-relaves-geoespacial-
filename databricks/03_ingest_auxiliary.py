# Databricks notebook source
# MAGIC %md
# MAGIC # Descargas auxiliares: WorldPop, Cochilco y USGS (Task 3)

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

from relaves.ingest.auxiliary import main

main()
dbutils.notebook.exit(json.dumps({"status": "ok"}))
