"""API de exposición: lista, detalle por depósito y ficha en markdown. Lee el snapshot parquet, sin base de datos."""

import os
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse

from relaves.fichas.facts import build_facts
from relaves.fichas.narrative import generate_narrative, render_ficha
from relaves.index.composite import INDICATORS

LIST_COLUMNS = ["deposit_id", "facility_name", "company_name", "region", "state", "exposure_index", "rank", "p05_rank", "p95_rank"]

app = FastAPI(
    title="Observatorio de exposición de depósitos de relaves",
    description="Índice de exposición multiamenaza (no probabilidad de falla) sobre el Catastro de Relaves Sernageomin 2025.",
)


def snapshot_dir() -> Path:
    return Path(os.environ.get("SNAPSHOT_DIR", "data/snapshot"))


@lru_cache(maxsize=4)
def _load(path: str) -> tuple[pd.DataFrame, set[str], dict[str, str]]:
    indicators = pd.read_parquet(Path(path) / "indicators.parquet")
    exposure = pd.read_parquet(Path(path) / "exposure_index.parquet")
    quarantine = pd.read_parquet(Path(path) / "quarantine.parquet")
    exposure = exposure.rename(columns={name: f"{name}_norm" for name in INDICATORS})
    merged = indicators.merge(exposure, on="deposit_id")
    reasons = dict(zip(quarantine["deposit_id"], quarantine["exclusion_reason"], strict=True))
    return merged.sort_values("rank"), set(indicators["deposit_id"]), reasons


def load_store():
    return _load(str(snapshot_dir()))


load_store.cache_clear = _load.cache_clear


def _records(frame: pd.DataFrame) -> list[dict]:
    return frame.astype(object).where(frame.notna(), None).to_dict(orient="records")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/depositos")
def list_deposits(
    region: str | None = None,
    state: str | None = None,
    limit: int = Query(50, ge=1, le=1000),
) -> list[dict]:
    ranked, _, _ = load_store()
    if region:
        ranked = ranked[ranked["region"].str.casefold() == region.casefold()]
    if state:
        ranked = ranked[ranked["state"].str.casefold() == state.casefold()]
    return _records(ranked[LIST_COLUMNS].head(limit))


@app.get("/deposito/{deposit_id}/exposicion")
def exposure(deposit_id: str) -> dict:
    ranked, known, quarantine = load_store()
    if deposit_id in quarantine:
        return {"deposit_id": deposit_id, "ranked": False, "exclusion_reason": quarantine[deposit_id]}
    if deposit_id not in known:
        raise HTTPException(status_code=404, detail=f"deposit {deposit_id} not found")
    row = ranked.loc[ranked["deposit_id"] == deposit_id].iloc[0]
    return {
        "deposit_id": deposit_id,
        "ranked": True,
        "exclusion_reason": None,
        "facility_name": row["facility_name"],
        "state": row["state"],
        "exposure_index": float(row["exposure_index"]),
        "rank": int(row["rank"]),
        "interval": {
            "median_rank": float(row["median_rank"]),
            "p05_rank": float(row["p05_rank"]),
            "p95_rank": float(row["p95_rank"]),
            "share_top50": float(row["share_top50"]),
        },
        "indicators": {name: float(row[f"{name}_norm"]) for name in INDICATORS},
        "inputs": {
            "seismic_zone": int(row["seismic_zone"]),
            "pop_5km": float(row["pop_5km"]),
            "river_distance_m": float(row["river_distance_m"]),
            "magnitude_t": float(row["magnitude_t"]),
        },
        "magnitude_imputed": bool(row["magnitude_imputed"]),
        "cluster_id": int(row["cluster_id"]),
    }


@app.get("/deposito/{deposit_id}/ficha", response_class=PlainTextResponse)
def sheet(deposit_id: str, narrativa: bool = True) -> PlainTextResponse:
    try:
        facts = build_facts(deposit_id, snapshot_dir())
    except KeyError as error:
        raise HTTPException(status_code=404, detail=f"deposit {deposit_id} not found") from error
    narrative = generate_narrative(facts) if narrativa else None
    return PlainTextResponse(render_ficha(facts, narrative), media_type="text/markdown; charset=utf-8")
