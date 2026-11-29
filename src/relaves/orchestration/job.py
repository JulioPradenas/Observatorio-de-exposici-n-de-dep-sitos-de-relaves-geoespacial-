"""Definición del Job semanal `relaves_weekly` como diccionario compatible con la API de Jobs."""

JOB_NAME = "relaves_weekly"
ENVIRONMENT_KEY = "env"
ENVIRONMENT_VERSION = "4"
SCHEDULE = {"quartz_cron_expression": "0 0 6 ? * MON", "timezone_id": "America/Santiago", "pause_status": "UNPAUSED"}
NOTEBOOK_TASKS = (
    ("ingest_catastro", "02_ingest_catastro"),
    ("ingest_auxiliary", "03_ingest_auxiliary"),
    ("seed_check", "04_seed_check"),
    ("features_geo", "05_features_geo"),
    ("load_bronze", "06_load_bronze"),
)
PIPELINE_TASK = "silver_gold"
SCORING_TASK = ("scoring_snapshot", "09_score")


def _notebook_task(key: str, notebook_dir: str, notebook: str) -> dict:
    return {
        "task_key": key,
        "notebook_task": {"notebook_path": f"{notebook_dir}/{notebook}", "source": "WORKSPACE"},
        "environment_key": ENVIRONMENT_KEY,
    }


def build_job_spec(notebook_dir: str, pipeline_id: str, dependencies: list[str]) -> dict:
    tasks: list[dict] = []
    previous: str | None = None

    def add(task: dict) -> None:
        nonlocal previous
        if previous:
            task["depends_on"] = [{"task_key": previous}]
        tasks.append(task)
        previous = task["task_key"]

    for key, notebook in NOTEBOOK_TASKS:
        add(_notebook_task(key, notebook_dir, notebook))
    add({"task_key": PIPELINE_TASK, "pipeline_task": {"pipeline_id": pipeline_id, "full_refresh": True}})
    key, notebook = SCORING_TASK
    add(_notebook_task(key, notebook_dir, notebook))
    return {
        "name": JOB_NAME,
        "tasks": tasks,
        "environments": [
            {"environment_key": ENVIRONMENT_KEY, "spec": {"environment_version": ENVIRONMENT_VERSION, "dependencies": dependencies}}
        ],
        "schedule": SCHEDULE,
        "max_concurrent_runs": 1,
    }
