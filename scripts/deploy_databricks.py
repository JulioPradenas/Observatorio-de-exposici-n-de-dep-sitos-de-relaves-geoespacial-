"""Despliega el código y los notebooks al workspace de Databricks.

Requiere DATABRICKS_HOST y DATABRICKS_TOKEN en el entorno.
El código viaja como zip a un Volume (el sistema de archivos del workspace no es fiable para importar);
los notebooks se importan por API.
"""

import base64
import io
import zipfile
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service import workspace

ROOT = Path(__file__).resolve().parents[1]
VOLUME = "/Volumes/workspace/relaves_bronze/raw"
CODE_ZIP = f"{VOLUME}/code/relaves_src.zip"
NOTEBOOK_MARKER = "# Databricks notebook source"


def build_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for pattern in ("src/relaves/**/*.py", "src/relaves/**/*.j2", "data/semillas/*.csv"):
            for path in sorted(ROOT.glob(pattern)):
                archive.write(path, path.relative_to(ROOT).as_posix())
    return buffer.getvalue()


def notebook_dir(user: str) -> str:
    return f"/Workspace/Users/{user}/relaves_deploy/databricks"


def deploy() -> None:
    client = WorkspaceClient()
    user = client.current_user.me().user_name
    client.files.upload(CODE_ZIP, io.BytesIO(build_zip()), overwrite=True)
    print(f"code -> {CODE_ZIP}")
    client.workspace.mkdirs(notebook_dir(user))
    for path in sorted((ROOT / "databricks").glob("*.py")):
        source = path.read_text()
        if not source.startswith(NOTEBOOK_MARKER):
            continue
        client.workspace.import_(
            path=f"{notebook_dir(user)}/{path.stem}",
            content=base64.b64encode(source.encode()).decode(),
            format=workspace.ImportFormat.SOURCE,
            language=workspace.Language.PYTHON,
            overwrite=True,
        )
        print(f"notebook -> {notebook_dir(user)}/{path.stem}")


if __name__ == "__main__":
    deploy()
