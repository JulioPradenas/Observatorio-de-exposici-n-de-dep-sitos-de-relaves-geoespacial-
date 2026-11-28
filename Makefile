.PHONY: lint test ingest features load dbt score snapshot rebuild

lint:
	uv run ruff check .

test:
	uv run pytest

ingest:
	uv run python -m relaves.ingest.catastro
	uv run python -m relaves.ingest.auxiliary

features:
	uv run python -m relaves.features.geo

load:
	uv run python -m relaves.load.bigquery

dbt:
	cd dbt && uv run dbt build

score:
	uv run python -m relaves.index.run

snapshot: score

rebuild: ingest features load dbt score
