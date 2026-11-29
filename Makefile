.PHONY: lint test ingest features score snapshot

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
