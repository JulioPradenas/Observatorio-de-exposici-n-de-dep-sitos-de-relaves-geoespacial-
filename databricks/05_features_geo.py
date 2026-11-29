# Databricks notebook source
# MAGIC %md
# MAGIC # Features geoespaciales (Task 5)

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

from relaves.features.geo import main

main()
dbutils.notebook.exit(json.dumps({"status": "ok"}))
