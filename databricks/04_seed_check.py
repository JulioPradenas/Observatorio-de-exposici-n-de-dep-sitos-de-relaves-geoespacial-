# Databricks notebook source
# MAGIC %md
# MAGIC # Validación de la semilla NCh433 contra el catastro (Task 4)

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json

import pandas as pd

from relaves.config import PATHS
from relaves.ingest.seed_check import SEED_PATH, validate_seed

catastro_path = sorted((PATHS["raw"] / "catastro").glob("run_date=*/catastro.parquet"))[-1]
errors = validate_seed(pd.read_csv(SEED_PATH, dtype={"cut_comuna": str}), pd.read_parquet(catastro_path, columns=["ID", "CUT_COM", "COMUNA"]))
if errors:
    raise ValueError(f"seed does not cover the catastro: {errors}")
dbutils.notebook.exit(json.dumps({"status": "ok", "seed_rows": len(pd.read_csv(SEED_PATH))}))
