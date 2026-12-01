# Tailings Deposit Exposure Observatory (Chile)

A composite **exposure** index for the 839 deposits in Chile's 2025 Tailings Catastro (Sernageomin), with Monte Carlo uncertainty, validation against historical failures, an API, an interactive map and a per-deposit sheet. It runs entirely on **Databricks Free Edition**, at no cost.

> **Exposure, not failure risk.** The index combines seismic hazard, nearby population, proximity to watercourses, deposit size and operating state. It does not use physical stability data, so it does not estimate the probability of failure, and a high rank describes a deposit's surroundings, not its owner's management.

![Map and ranking](docs/img/02_pagina_completa.png)

**To present it:** `make dbx-status && make dbx-up` (Databricks) or `make demo-local` (no workspace needed). Full steps, demo script and troubleshooting: [docs/07_runbook.md](docs/07_runbook.md).

## What it answers

Where should an inspector or consultancy look first? 831 deposits are ranked (8 are quarantined as `eliminado`), each with its baseline rank, the median and the 5th to 95th percentile rank across 1,000 methodological scenarios, and a sheet whose every number traces to the data.

## Architecture

```
Public sources -> Lakeflow Job (weekly) -> Delta bronze -> Lakeflow SQL pipeline (silver/gold, expectations)
               -> Python scoring (index, Monte Carlo, sensitivity) -> snapshot parquet
               -> Databricks Apps: FastAPI + Streamlit/pydeck map
```

Details and the production design that is documented but not implemented: [docs/04_arquitectura.md](docs/04_arquitectura.md).

## Data and method

| Source | Use |
|---|---|
| Catastro de Relaves 2025 (Sernageomin) | 839 deposits: company, state, type, tonnage, location |
| WorldPop Chile 2025 (100 m) | population within 2, 5 and 10 km |
| HydroRIVERS v10 | distance to the nearest watercourse |
| NCh433 (DS 61/2011) | seismic zone per comuna |
| USGS FDSN | M6+ earthquakes within 100 km (context) |
| Cochilco yearbook | company match rate (reported, not scored) |

Method (OECD/JRC composite-indicator steps, weights, imputation, sensitivity): [docs/03_metodologia.md](docs/03_metodologia.md). Sources and how the seismic seed was built: [docs/02_fuentes.md](docs/02_fuentes.md).

## Results

- Silver 831 + quarantine 8 = 839 catastro records; all pipeline expectations pass.
- Dropping any one indicator except *state* leaves the ranking nearly unchanged (Spearman >= 0.89); dropping *state* lowers it to 0.62.
- Historical controls, reported as found: El Cobre (1965) deposits rank 64, 87 and 356 of 831; Las Palmas (2010) ranks 555. The index measures present-day exposure and does not reconstruct those years. See [docs/05_validacion.md](docs/05_validacion.md).
- Example sheets: [docs/fichas_ejemplo/](docs/fichas_ejemplo/).
- Cochilco match rate is 7.2% (4.2% for abandoned deposits).

## Run it

Local checks and development:

```bash
uv sync
uv run ruff check .
uv run pytest -m "not data"
uv run python -m relaves.index.run        # scores data/snapshot/indicators.parquet
```

On Databricks Free Edition (token in `DATABRICKS_TOKEN`, host in `DATABRICKS_HOST`; see [databricks/README.md](databricks/README.md)):

```bash
PYTHONPATH=src uv run python scripts/deploy_databricks.py   # code zip, notebooks, pipeline, weekly job
PYTHONPATH=src uv run python scripts/run_job.py             # run the whole flow once
uv run python scripts/deploy_app.py api                     # FastAPI app
uv run python scripts/deploy_app.py map                     # Streamlit map
make dbx-status                                             # state of apps, job, pipeline, snapshot
make dbx-up                                                 # restart apps after the 24 h shutdown
```

API: `GET /depositos`, `GET /deposito/{id}/exposicion`, `GET /deposito/{id}/ficha`, `GET /health`. Excluded deposits answer `200` with `ranked: false` and the exclusion reason; unknown ids answer `404`.

## Limitations

- Seismic zone is per comuna (NCh433 Table 4.1); in regions I-III and XI it is read from the standard's figure (about 0.1 degrees of uncertainty).
- 54 deposit sizes are imputed by the median of their type and flagged as such.
- HydroRIVERS omits small and dry streams, so proximity to water may be understated in the north.
- Free Edition: Databricks Apps stop after 24 hours and compute has a daily quota; HydroSHEDS blocks Databricks, so the river layer is uploaded once by hand.
- No physical stability data: no failure probability.
