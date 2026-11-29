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
from databricks.sdk.service import jobs, pipelines, workspace

from relaves.orchestration.job import JOB_NAME, build_job_spec

ROOT = Path(__file__).resolve().parents[1]
VOLUME = "/Volumes/workspace/relaves_bronze/raw"
CODE_ZIP = f"{VOLUME}/code/relaves_src.zip"
NOTEBOOK_MARKER = "# Databricks notebook source"
SQL_MARKER = "-- Databricks notebook source"
PIPELINE_NAME = "relaves_silver_gold"


def build_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for pattern in ("src/relaves/**/*.py", "src/relaves/**/*.j2", "data/semillas/*.csv"):
            for path in sorted(ROOT.glob(pattern)):
                archive.write(path, path.relative_to(ROOT).as_posix())
    return buffer.getvalue()


def notebook_dir(user: str) -> str:
    return f"/Workspace/Users/{user}/relaves_deploy/databricks"


def pipeline_dir(user: str) -> str:
    return f"/Workspace/Users/{user}/relaves_deploy/pipelines"


def deploy_pipeline(client: WorkspaceClient, user: str) -> str:
    client.workspace.mkdirs(pipeline_dir(user))
    libraries = []
    for path in sorted((ROOT / "databricks" / "pipelines").glob("*.sql")):
        source = path.read_text()
        assert source.startswith(SQL_MARKER), path
        target = f"{pipeline_dir(user)}/{path.stem}"
        client.workspace.import_(
            path=target,
            content=base64.b64encode(source.encode()).decode(),
            format=workspace.ImportFormat.SOURCE,
            language=workspace.Language.SQL,
            overwrite=True,
        )
        libraries.append(pipelines.PipelineLibrary(notebook=pipelines.NotebookLibrary(path=target)))
    spec = {
        "name": PIPELINE_NAME,
        "catalog": "workspace",
        "schema": "relaves_silver",
        "serverless": True,
        "continuous": False,
        "libraries": libraries,
    }
    existing = [item for item in client.pipelines.list_pipelines() if item.name == PIPELINE_NAME]
    if existing:
        pipeline_id = existing[0].pipeline_id
        client.pipelines.update(pipeline_id=pipeline_id, **spec)
    else:
        pipeline_id = client.pipelines.create(**spec).pipeline_id
    print(f"pipeline {PIPELINE_NAME} -> {pipeline_id} ({len(libraries)} files)")
    return pipeline_id


def deploy_job(client: WorkspaceClient, user: str, pipeline_id: str) -> int:
    dependencies = [line.strip() for line in (ROOT / "databricks" / "requirements.txt").read_text().splitlines() if line.strip()]
    settings = jobs.JobSettings.from_dict(build_job_spec(notebook_dir(user), pipeline_id, dependencies))
    existing = [job for job in client.jobs.list(name=JOB_NAME)]
    if existing:
        job_id = existing[0].job_id
        client.jobs.reset(job_id, settings)
    else:
        job_id = client.jobs.create(
            name=settings.name,
            tasks=settings.tasks,
            environments=settings.environments,
            schedule=settings.schedule,
            max_concurrent_runs=settings.max_concurrent_runs,
        ).job_id
    print(f"job {JOB_NAME} -> {job_id}")
    return job_id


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
    pipeline_id = deploy_pipeline(client, user)
    deploy_job(client, user, pipeline_id)


if __name__ == "__main__":
    deploy()
