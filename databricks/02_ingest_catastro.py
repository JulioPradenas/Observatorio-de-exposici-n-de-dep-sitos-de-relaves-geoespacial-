# Databricks notebook source
# MAGIC %md
# MAGIC # Ingesta del catastro Sernageomin (Task 2)

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

from relaves.ingest.catastro import main

main()
dbutils.notebook.exit(json.dumps({"status": "ok"}))
