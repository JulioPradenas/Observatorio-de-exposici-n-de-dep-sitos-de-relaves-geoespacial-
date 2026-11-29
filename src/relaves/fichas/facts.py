"""Cifras de una ficha: todo ya formateado como texto (es-CL) y trazable al registro."""

from pathlib import Path

import pandas as pd

from relaves.index.composite import INDICATORS

SOURCES = [
    "Catastro de Relaves Sernageomin 2025 (FeatureServer GeoIDE MINVU), consultado el 28-11-2026",
    "WorldPop Chile 2025, 100 m (R2025A v1)",
    "HydroRIVERS v10, Sudamérica (HydroSHEDS)",
    "NCh433 Of.1996 Mod.2009 (DS 61/2011), zonificación sísmica por comuna",
    "USGS FDSN Event API, sismos M6+ desde 1960, consultado el 28-11-2026",
]
NO_INFO = "sin información"


def fmt_int(value: float) -> str:
    return f"{round(float(value)):,}".replace(",", ".")


def fmt_dec(value: float, digits: int = 1) -> str:
    return f"{float(value):,.{digits}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def _text(value) -> str:
    return NO_INFO if value is None or pd.isna(value) else str(value)


def build_facts(deposit_id: str, snapshot_dir: Path) -> dict:
    snapshot_dir = Path(snapshot_dir)
    indicators = pd.read_parquet(snapshot_dir / "indicators.parquet")
    match = indicators.loc[indicators["deposit_id"] == deposit_id]
    if match.empty:
        quarantine = pd.read_parquet(snapshot_dir / "quarantine.parquet")
        excluded = quarantine.loc[quarantine["deposit_id"] == deposit_id]
        if excluded.empty:
            raise KeyError(deposit_id)
        return {"deposit_id": deposit_id, "ranked": False, "exclusion_reason": excluded.iloc[0]["exclusion_reason"], "sources": SOURCES}
    exposure = pd.read_parquet(snapshot_dir / "exposure_index.parquet")
    row = match.iloc[0]
    scored = exposure.loc[exposure["deposit_id"] == deposit_id].iloc[0]
    facts = {
        "deposit_id": deposit_id,
        "ranked": True,
        "facility_name": _text(row["facility_name"]),
        "company_name": _text(row["company_name"]),
        "company_rut": _text(row["company_rut"]) if pd.notna(row["company_rut"]) else "sin RUT informado",
        "region": _text(row["region"]),
        "comuna": _text(row["comuna"]),
        "deposit_type": _text(row["deposit_type"]),
        "construction_method": _text(row["construction_method"]),
        "state": _text(row["state"]),
        "rank": str(int(scored["rank"])),
        "n_ranked": str(len(exposure)),
        "exposure_index": fmt_dec(scored["exposure_index"], 1),
        "median_rank": fmt_int(scored["median_rank"]),
        "p05_rank": fmt_int(scored["p05_rank"]),
        "p95_rank": fmt_int(scored["p95_rank"]),
        "share_top50": fmt_int(scored["share_top50"] * 100),
        "seismic_zone": str(int(row["seismic_zone"])),
        "seismic_ao_g": fmt_dec(row["seismic_ao_g"], 2),
        "pop_2km": fmt_int(row["pop_2km"]),
        "pop_5km": fmt_int(row["pop_5km"]),
        "pop_10km": fmt_int(row["pop_10km"]),
        "river_distance_m": fmt_int(row["river_distance_m"]),
        "magnitude_t": fmt_int(row["magnitude_t"]),
        "magnitude_imputed": "sí" if row["magnitude_imputed"] else "no",
        "state_score": fmt_dec(row["state_score"], 2),
        "quakes_m6_100km": fmt_int(row["quakes_m6_100km"]),
        "pop_radii_km": "2, 5 y 10",
        "quake_radius_km": "100",
        "quake_min_magnitude": "6",
        "top_n": "50",
        "n_scenarios": "1.000",
        "norm_scale": "0 a 100",
        "sources": SOURCES,
    }
    facts.update({f"norm_{name}": fmt_int(scored[name] * 100) for name in INDICATORS})
    return facts
