"""Despliega una Databricks App (carpeta databricks/apps/<nombre>) con el paquete `relaves` y el snapshot.

Uso: python scripts/deploy_app.py api
Requiere DATABRICKS_HOST y DATABRICKS_TOKEN en el entorno y el snapshot en data/snapshot.
"""

import io
import sys
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service import workspace
from databricks.sdk.service.apps import App, AppDeployment

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_FILES = ("indicators.parquet", "exposure_index.parquet", "quarantine.parquet")


def bundle_files(name: str) -> dict[str, Path]:
    app_dir = ROOT / "databricks" / "apps" / name
    files = {path.relative_to(app_dir).as_posix(): path for path in app_dir.rglob("*") if path.is_file()}
    for pattern in ("*.py", "*.j2"):
        files.update({path.relative_to(ROOT / "src").as_posix(): path for path in (ROOT / "src" / "relaves").rglob(pattern)})
    files.update({f"snapshot/{file}": ROOT / "data" / "snapshot" / file for file in SNAPSHOT_FILES})
    return files


def deploy(name: str) -> None:
    client = WorkspaceClient()
    user = client.current_user.me().user_name
    target = f"/Workspace/Users/{user}/relaves_apps/{name}"
    app_name = f"relaves-{name}"
    for relative, path in bundle_files(name).items():
        client.workspace.mkdirs(str(Path(target, relative).parent))
        client.workspace.upload(f"{target}/{relative}", io.BytesIO(path.read_bytes()), format=workspace.ImportFormat.AUTO, overwrite=True)
    print(f"uploaded {len(bundle_files(name))} files to {target}")
    try:
        client.apps.get(app_name)
    except NotFound:
        client.apps.create_and_wait(App(name=app_name, description=f"Observatorio de exposición de relaves ({name})"))
    deployment = client.apps.deploy_and_wait(app_name, AppDeployment(source_code_path=target))
    app = client.apps.get(app_name)
    deployment_status = deployment.status
    print(f"deployment: {deployment_status.state.value if deployment_status else None}")
    print(f"app status: {app.app_status.state.value if app.app_status else None}")
    print(f"url: {app.url}")


if __name__ == "__main__":
    deploy(sys.argv[1])
