"""Incertidumbre del índice: Monte Carlo sobre decisiones de construcción y sensibilidad drop-one (OECD/JRC)."""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from relaves.config import RANDOM_SEED
from relaves.index.composite import INDICATORS, IndexSpec, aggregate, compute_index, indicator_matrix, normalize

NORMALIZATIONS = ("minmax", "zscore", "rank")
AGGREGATIONS = ("arithmetic", "geometric")
POP_RADII_KM = (2, 5, 10)
RIVER_DECAYS_M = (2000.0, 5000.0, 10000.0)
MAGNITUDE_SOURCES = ("tonnage", "volume")
TOP_N = 50


def sample_specs(n: int = 1000, seed: int = RANDOM_SEED) -> list[IndexSpec]:
    rng = np.random.default_rng(seed)
    weights = rng.dirichlet([5.0] * len(INDICATORS), size=n - 1)
    specs = [IndexSpec()]
    for row in weights:
        specs.append(
            IndexSpec(
                normalization=str(rng.choice(NORMALIZATIONS)),
                weights=tuple(float(w) for w in row / row.sum()),
                aggregation=str(rng.choice(AGGREGATIONS)),
                pop_radius_km=int(rng.choice(POP_RADII_KM)),
                river_decay_m=float(rng.choice(RIVER_DECAYS_M)),
                magnitude_source=str(rng.choice(MAGNITUDE_SOURCES)),
            )
        )
    return specs


def _ranks(df: pd.DataFrame, specs: list[IndexSpec]) -> pd.DataFrame:
    matrices: dict[tuple, pd.DataFrame] = {}
    columns = {}
    for position, spec in enumerate(specs):
        key = (spec.pop_radius_km, spec.river_decay_m, spec.magnitude_source)
        if key not in matrices:
            matrices[key] = indicator_matrix(df, spec)
        index = aggregate(normalize(matrices[key], spec.normalization), spec)
        columns[position] = index.rank(method="min", ascending=False)
    return pd.DataFrame(columns)


def monte_carlo(df: pd.DataFrame, specs: list[IndexSpec]) -> pd.DataFrame:
    ranks = _ranks(df, specs)
    values = ranks.to_numpy()
    result = pd.DataFrame(
        {
            "deposit_id": ranks.index.to_numpy(),
            "base_rank": values[:, 0].astype(int),
            "median_rank": np.median(values, axis=1),
            "p05_rank": np.percentile(values, 5, axis=1),
            "p95_rank": np.percentile(values, 95, axis=1),
            "share_top50": (values <= TOP_N).mean(axis=1),
        }
    )
    return result.reset_index(drop=True)


def drop_one_sensitivity(df: pd.DataFrame) -> pd.DataFrame:
    base = compute_index(df).set_index("deposit_id")["exposure_index"]
    rows = []
    for position, name in enumerate(INDICATORS):
        weights = tuple(0.0 if i == position else 1.0 / (len(INDICATORS) - 1) for i in range(len(INDICATORS)))
        reduced = compute_index(df, IndexSpec(weights=weights)).set_index("deposit_id")["exposure_index"]
        rows.append((name, float(spearmanr(base, reduced.reindex(base.index)).statistic)))
    return pd.DataFrame(rows, columns=["dropped_indicator", "spearman_vs_base"])


def indicator_correlation(df: pd.DataFrame) -> pd.DataFrame:
    return indicator_matrix(df, IndexSpec()).corr(method="spearman")
