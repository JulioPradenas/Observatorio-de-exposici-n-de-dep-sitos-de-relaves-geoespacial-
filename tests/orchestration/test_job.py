import itertools
from pathlib import Path

from relaves.orchestration.job import build_job_spec

ROOT = Path(__file__).resolve().parents[2]
SPEC = build_job_spec("/Workspace/Users/x/relaves_deploy/databricks", "pipeline-123", ["geopandas"])


def test_job_has_expected_task_order():
    assert [task["task_key"] for task in SPEC["tasks"]] == [
        "ingest_catastro", "ingest_auxiliary", "seed_check", "features_geo", "load_bronze", "silver_gold", "scoring_snapshot",
    ]  # fmt: skip


def test_each_task_depends_on_the_previous_one():
    tasks = SPEC["tasks"]
    assert "depends_on" not in tasks[0]
    for previous, task in itertools.pairwise(tasks):
        assert task["depends_on"] == [{"task_key": previous["task_key"]}]


def test_schedule_is_weekly_monday_santiago():
    assert SPEC["schedule"]["quartz_cron_expression"] == "0 0 6 ? * MON"
    assert SPEC["schedule"]["timezone_id"] == "America/Santiago"


def test_pipeline_task_points_to_pipeline():
    task = next(task for task in SPEC["tasks"] if task["task_key"] == "silver_gold")
    assert task["pipeline_task"]["pipeline_id"] == "pipeline-123"


def test_every_notebook_task_has_a_notebook_file():
    for task in SPEC["tasks"]:
        if "notebook_task" in task:
            name = task["notebook_task"]["notebook_path"].rsplit("/", 1)[1]
            assert (ROOT / "databricks" / f"{name}.py").exists(), name
            assert task["environment_key"] == SPEC["environments"][0]["environment_key"]


def test_no_concurrent_runs():
    assert SPEC["max_concurrent_runs"] == 1
