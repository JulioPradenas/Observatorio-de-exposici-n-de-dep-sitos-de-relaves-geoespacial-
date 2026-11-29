"""Ejecuta el Job semanal completo y muestra el estado de cada tarea.

Uso: python scripts/run_job.py
"""

import sys

from databricks.sdk import WorkspaceClient

from relaves.orchestration.job import JOB_NAME


def run() -> int:
    client = WorkspaceClient()
    job_id = next(job.job_id for job in client.jobs.list(name=JOB_NAME))
    waiter = client.jobs.run_now(job_id)
    try:
        waiter.result()
    except Exception as exc:
        print(f"run did not finish cleanly: {str(exc)[:200]}")
    run = client.jobs.get_run(waiter.run_id)
    latest = {}
    for task in run.tasks:
        if task.task_key not in latest or (task.attempt_number or 0) >= (latest[task.task_key].attempt_number or 0):
            latest[task.task_key] = task
    tasks = list(latest.values())
    for task in tasks:
        result = task.state.result_state.value if task.state.result_state else task.state.life_cycle_state.value
        seconds = round((task.execution_duration or 0) / 1000)
        print(f"{task.task_key:18s} {result:10s} {seconds}s")
    failed = [task for task in tasks if not task.state.result_state or task.state.result_state.value != "SUCCESS"]
    for task in failed[:1]:
        try:
            output = client.jobs.get_run_output(task.run_id)
            print(f"error in {task.task_key}: {output.error}")
            print((output.error_trace or "")[-1500:])
        except Exception as exc:
            print(f"no output for {task.task_key}: {str(exc)[:150]}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())
