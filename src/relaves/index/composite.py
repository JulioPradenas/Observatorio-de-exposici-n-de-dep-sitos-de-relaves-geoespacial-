"""Índice compuesto de exposición (Handbook OECD/JRC): indicadores, normalización, ponderación y agregación.

Mide exposición, no probabilidad de falla.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

INDICATORS = ("seismic", "population", "water", "magnitude", "state")
GEOMETRIC_OFFSET = 0.01


@dataclass(frozen=True)
class IndexSpec:
    normalization: Literal["minmax", "zscore", "rank"] = "minmax"
    weights: tuple[float, ...] = (0.2,) * 5
    aggregation: Literal["arithmetic", "geometric"] = "arithmetic"
    pop_radius_km: Literal[2, 5, 10] = 5
    river_decay_m: float = 5000.0
    magnitude_source: Literal["tonnage", "volume"] = "tonnage"

    def __post_init__(self) -> None:
        if len(self.weights) != len(INDICATORS):
            raise ValueError(f"weights must have {len(INDICATORS)} values, got {len(self.weights)}")
        if abs(sum(self.weights) - 1.0) > 1e-9:
            raise ValueError(f"weights must sum to 1, got {sum(self.weights)}")


def _impute_volume(df: pd.DataFrame) -> pd.Series:
    volume = df["authorized_volume_m3"].where(df["authorized_volume_m3"] > 0)
    type_median = volume.groupby(df["deposit_type"]).transform("median")
    return volume.fillna(type_median).fillna(volume.median())


def indicator_matrix(df: pd.DataFrame, spec: IndexSpec) -> pd.DataFrame:
    magnitude = df["magnitude_t"] if spec.magnitude_source == "tonnage" else _impute_volume(df)
    matrix = pd.DataFrame(
        {
            "seismic": df["seismic_ao_g"],
            "population": np.log1p(df[f"pop_{spec.pop_radius_km}km"]),
            "water": np.exp(-df["river_distance_m"] / spec.river_decay_m),
            "magnitude": np.log1p(magnitude),
            "state": df["state_score"],
        }
    )
    matrix.index = df["deposit_id"].to_numpy()
    matrix.index.name = "deposit_id"
    return matrix[list(INDICATORS)].astype(float)


def _minmax(matrix: pd.DataFrame) -> pd.DataFrame:
    span = (matrix.max() - matrix.min()).replace(0, np.nan)
    return ((matrix - matrix.min()) / span).fillna(0.0)


def normalize(matrix: pd.DataFrame, method: str) -> pd.DataFrame:
    if method == "minmax":
        return _minmax(matrix)
    if method == "zscore":
        std = matrix.std(ddof=0).replace(0, np.nan)
        return _minmax(((matrix - matrix.mean()) / std).fillna(0.0))
    if method == "rank":
        return matrix.rank(pct=True)
    raise ValueError(f"unknown normalization: {method}")


def aggregate(normalized: pd.DataFrame, spec: IndexSpec) -> pd.Series:
    weights = pd.Series(spec.weights, index=list(INDICATORS))
    values = normalized[list(INDICATORS)]
    if spec.aggregation == "arithmetic":
        return (values * weights).sum(axis=1) * 100
    geometric = np.exp((np.log(values + GEOMETRIC_OFFSET) * weights).sum(axis=1))
    return ((geometric - GEOMETRIC_OFFSET) * 100).clip(0, 100)


def compute_index(df: pd.DataFrame, spec: IndexSpec | None = None) -> pd.DataFrame:
    spec = spec or IndexSpec()
    normalized = normalize(indicator_matrix(df, spec), spec.normalization)
    result = normalized.copy()
    result.insert(0, "exposure_index", aggregate(normalized, spec))
    result.insert(1, "rank", result["exposure_index"].rank(method="min", ascending=False).astype(int))
    return result.reset_index()
