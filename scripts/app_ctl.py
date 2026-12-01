"""Estado y encendido de las Databricks Apps y del Job del observatorio.

Uso:
    python scripts/app_ctl.py status        # estado de apps, job, pipeline y snapshot en el Volume
    python scripts/app_ctl.py up            # enciende las apps apagadas (api y map); redeploy si el código se perdió
    python scripts/app_ctl.py down          # apaga las apps

Requiere DATABRICKS_HOST y DATABRICKS_TOKEN en el entorno.
"""

import sys
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from databricks.sdk.service.apps import ApplicationState, ComputeState

from relaves.orchestration.job import JOB_NAME

APPS = ("relaves-api", "relaves-map")
SNAPSHOT_VOLUME = "/Volumes/workspace/relaves_bronze/raw/snapshot"
PIPELINE_NAME = "relaves_silver_gold"


def describe_app(client: WorkspaceClient, name: str) -> str:
    try:
        app = client.apps.get(name)
    except NotFound:
        return f"{name:12s} NO EXISTE (correr: uv run python scripts/deploy_app.py {name.removeprefix('relaves-')})"
    compute = app.compute_status.state.value if app.compute_status and app.compute_status.state else "?"
    state = app.app_status.state.value if app.app_status and app.app_status.state else "?"
    return f"{name:12s} compute={compute:9s} app={state:11s} {app.url or ''}"


def status(client: WorkspaceClient) -> None:
    for name in APPS:
        print(describe_app(client, name))
    jobs = list(client.jobs.list(name=JOB_NAME))
    print(f"job {JOB_NAME}: {'id ' + str(jobs[0].job_id) if jobs else 'NO EXISTE (correr scripts/deploy_databricks.py)'}")
    pipelines = [item for item in client.pipelines.list_pipelines() if item.name == PIPELINE_NAME]
    print(f"pipeline {PIPELINE_NAME}: {'id ' + pipelines[0].pipeline_id if pipelines else 'NO EXISTE'}")
    try:
        files = [entry.name for entry in client.files.list_directory_contents(SNAPSHOT_VOLUME)]
        print(f"snapshot en Volume: {', '.join(sorted(files)) or 'vacío'}")
    except NotFound:
        print("snapshot en Volume: NO EXISTE (correr scripts/run_job.py)")


def wait_until_running(client: WorkspaceClient, name: str, timeout_seconds: int = 180) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        state = client.apps.get(name).app_status
        if state and state.state == ApplicationState.RUNNING:
            return
        time.sleep(5)


def up(client: WorkspaceClient) -> None:
    for name in APPS:
        try:
            app = client.apps.get(name)
        except NotFound:
            print(f"{name}: no existe; correr uv run python scripts/deploy_app.py {name.removeprefix('relaves-')}")
            continue
        if app.compute_status and app.compute_status.state == ComputeState.ACTIVE:
            print(f"{name}: ya activa")
        else:
            client.apps.start_and_wait(name)
            print(f"{name}: encendida")
        wait_until_running(client, name)
        print(describe_app(client, name))
    print("Abrir las URLs con sesión iniciada en el workspace (las Apps no aceptan token).")


def down(client: WorkspaceClient) -> None:
    for name in APPS:
        try:
            client.apps.stop_and_wait(name)
            print(f"{name}: apagada")
        except NotFound:
            print(f"{name}: no existe")


COMMANDS = {"status": status, "up": up, "down": down}

if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[command](WorkspaceClient())
