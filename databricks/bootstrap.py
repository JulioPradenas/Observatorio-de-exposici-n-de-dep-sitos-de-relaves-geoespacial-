# Databricks notebook source
# MAGIC %md
# MAGIC Celda común: deja `relaves` importable. En Databricks extrae el zip de código del Volume a disco local
# MAGIC (`scripts/deploy_databricks.py` lo sube); en local usa el repo. Cada notebook la invoca con `%run ./bootstrap`.

# COMMAND ----------

import sys
import tempfile
import zipfile
from pathlib import Path

CODE_ZIP = Path("/Volumes/workspace/relaves_bronze/raw/code/relaves_src.zip")

if CODE_ZIP.exists():
    REPO_ROOT = Path(tempfile.mkdtemp(prefix="relaves_code_"))
    with zipfile.ZipFile(CODE_ZIP) as archive:
        archive.extractall(REPO_ROOT)
else:
    here = Path.cwd().resolve()
    REPO_ROOT = next(path for path in [here, *here.parents] if (path / "pyproject.toml").exists())
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from relaves.config import DATA_DIR, PATHS  # noqa: E402

print(f"repo: {REPO_ROOT}\ndata: {DATA_DIR}\n{ {name: str(path) for name, path in PATHS.items()} }")
