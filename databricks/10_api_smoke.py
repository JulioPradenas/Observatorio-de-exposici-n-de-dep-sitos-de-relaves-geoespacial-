# Databricks notebook source
# MAGIC %md
# MAGIC # Smoke test de la API dentro de Databricks (Task 13)
# MAGIC Ejecuta los endpoints con `TestClient` sobre el snapshot del Volume, incluida la narrativa con el LLM del workspace.

# COMMAND ----------

# MAGIC %run ./bootstrap

# COMMAND ----------

import json
import os

import pandas as pd

from fastapi.testclient import TestClient

from relaves.config import PATHS

os.environ["SNAPSHOT_DIR"] = str(PATHS["snapshot"])
from relaves.api.main import app  # noqa: E402

client = TestClient(app)
report = {}
for path in ["/health", "/depositos?limit=2", "/deposito/0374-7C/exposicion", "/deposito/nope/exposicion"]:
    response = client.get(path)
    report[path] = {"status": response.status_code, "body": response.text[:160]}
excluded_id = pd.read_parquet(PATHS["snapshot"] / "quarantine.parquet")["deposit_id"].iloc[0]
excluded = client.get(f"/deposito/{excluded_id}/exposicion")
report["excluded"] = {"status": excluded.status_code, "body": excluded.text}
sheet = client.get("/deposito/0694-5C/ficha")
paragraphs = sheet.text.split("\n\n")
report["/deposito/0694-5C/ficha"] = {
    "status": sheet.status_code,
    "content_type": sheet.headers["content-type"],
    "has_llm_narrative": not paragraphs[2].startswith("## "),
    "first_paragraph_after_banner": paragraphs[2][:200],
}
dbutils.notebook.exit(json.dumps(report, indent=1, ensure_ascii=False))
