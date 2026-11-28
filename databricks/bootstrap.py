# Databricks notebook source
# MAGIC %md
# MAGIC Celda común: pone `src/` del repo en `sys.path`. Cada notebook la invoca con `%run ./bootstrap`.

# COMMAND ----------

import sys
from pathlib import Path

here = Path.cwd().resolve()
REPO_ROOT = next(path for path in [here, *here.parents] if (path / "pyproject.toml").exists())
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from relaves.config import DATA_DIR, PATHS  # noqa: E402

print(f"repo: {REPO_ROOT}\ndata: {DATA_DIR}\n{ {name: str(path) for name, path in PATHS.items()} }")
