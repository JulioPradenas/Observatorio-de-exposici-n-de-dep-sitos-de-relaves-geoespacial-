"""Ejecuta un notebook desplegado como job serverless de un solo uso y muestra su resultado.

Uso: python scripts/run_databricks.py 06_load_bronze [versión_de_entorno]
"""

import sys
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service import compute, jobs
from deploy_databricks import notebook_dir

ROOT = Path(__file__).resolve().parents[1]


def run(notebook: str, environment_version: str = "4") -> int:
    client = WorkspaceClient()
    user = client.current_user.me().user_name
    dependencies = [line.strip() for line in (ROOT / "databricks" / "requirements.txt").read_text().splitlines() if line.strip()]
    waiter = client.jobs.submit(
        run_name=f"relaves-{notebook}",
        tasks=[
            jobs.SubmitTask(
                task_key="main",
                notebook_task=jobs.NotebookTask(notebook_path=f"{notebook_dir(user)}/{notebook}", source=jobs.Source.WORKSPACE),
                environment_key="env",
            )
        ],
        environments=[
            jobs.JobEnvironment(
                environment_key="env",
                spec=compute.Environment(environment_version=environment_version, dependencies=dependencies),
            )
        ],
    )
    try:
        waiter.result()
    except Exception as exc:
        print(f"run did not finish cleanly: {str(exc)[:200]}")
    finished = client.jobs.get_run(waiter.run_id)
    output = client.jobs.get_run_output(finished.tasks[0].run_id)
    print(f"state: {finished.state.result_state}")
    if output.error:
        print(f"error: {output.error}")
        print((output.error_trace or "")[-2000:])
        return 1
    if output.notebook_output and output.notebook_output.result:
        print(output.notebook_output.result)
    return 0


if __name__ == "__main__":
    sys.exit(run(*sys.argv[1:3]))
