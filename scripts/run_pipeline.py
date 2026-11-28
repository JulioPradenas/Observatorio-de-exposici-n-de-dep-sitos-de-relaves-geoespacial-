"""Ejecuta el pipeline silver/gold con refresco completo y espera el resultado.

Uso: python scripts/run_pipeline.py
"""

import sys
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.pipelines import UpdateInfoState
from deploy_databricks import PIPELINE_NAME

TERMINAL = {UpdateInfoState.COMPLETED, UpdateInfoState.FAILED, UpdateInfoState.CANCELED}


def run() -> int:
    client = WorkspaceClient()
    pipeline_id = next(item.pipeline_id for item in client.pipelines.list_pipelines() if item.name == PIPELINE_NAME)
    update_id = client.pipelines.start_update(pipeline_id, full_refresh=True).update_id
    state = None
    while state not in TERMINAL:
        time.sleep(10)
        state = client.pipelines.get_update(pipeline_id, update_id).update.state
        print(f"update {update_id}: {state.value}")
    if state != UpdateInfoState.COMPLETED:
        for event in client.pipelines.list_pipeline_events(pipeline_id, max_results=50, order_by=["timestamp desc"]):
            if event.level and event.level.value == "ERROR":
                print(f"ERROR {event.event_type}: {(event.message or '')[:600]}")
                if event.error and event.error.exceptions:
                    print("   ", event.error.exceptions[0].message[:600])
                break
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run())
