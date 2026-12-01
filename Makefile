.PHONY: lint test ingest features score snapshot demo-local dbx-deploy dbx-run dbx-status dbx-up dbx-down

# Mapa local con el snapshot versionado (sin Databricks): http://localhost:8501
demo-local:
	SNAPSHOT_DIR=data/snapshot PYTHONPATH=src uv run streamlit run src/relaves/app/streamlit_app.py

# Databricks (requiere DATABRICKS_HOST y DATABRICKS_TOKEN). Ver docs/07_runbook.md
dbx-deploy:
	PYTHONPATH=src uv run python scripts/deploy_databricks.py
	uv run python scripts/deploy_app.py api
	uv run python scripts/deploy_app.py map

dbx-run:
	PYTHONPATH=src uv run python scripts/run_job.py

dbx-status:
	PYTHONPATH=src uv run python scripts/app_ctl.py status

dbx-up:
	PYTHONPATH=src uv run python scripts/app_ctl.py up

dbx-down:
	PYTHONPATH=src uv run python scripts/app_ctl.py down

lint:
	uv run ruff check .

test:
	uv run pytest

# Local: descarga fuentes y calcula features. Subir data/ al Volume de Databricks a mano
# o dejar que el Job `relaves_weekly` haga todo dentro del workspace.
ingest:
	uv run python -m relaves.ingest.catastro
	uv run python -m relaves.ingest.auxiliary

features:
	uv run python -m relaves.features.geo

score:
	uv run python -m relaves.index.run

snapshot: score
