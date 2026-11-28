import numpy as np
import pandas as pd
import pytest

from relaves.index.composite import INDICATORS, IndexSpec, aggregate, compute_index, indicator_matrix, normalize


def _indicators(n: int = 6, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "deposit_id": [f"d{i}" for i in range(n)],
            "deposit_type": [("tranque", "tranque", "deposito", "deposito", "tranque", None)[i % 6] for i in range(n)],
            "seismic_ao_g": rng.choice([0.2, 0.3, 0.4], n),
            "pop_2km": rng.uniform(0, 500, n),
            "pop_5km": rng.uniform(0, 5_000, n),
            "pop_10km": rng.uniform(0, 50_000, n),
            "river_distance_m": rng.uniform(1, 4_000, n),
            "magnitude_t": rng.uniform(1e3, 1e7, n),
            "magnitude_imputed": [False] * n,
            "authorized_volume_m3": rng.uniform(1e3, 1e7, n),
            "state_score": rng.choice([0.33, 0.67, 1.0], n),
        }
    )


def test_minmax_bounds():
    matrix = indicator_matrix(_indicators(), IndexSpec())
    normalized = normalize(matrix, "minmax")
    assert normalized.min().min() == pytest.approx(0.0)
    assert normalized.max().max() == pytest.approx(1.0)
    assert list(normalized.columns) == list(INDICATORS)


@pytest.mark.parametrize("method", ["minmax", "zscore", "rank"])
def test_normalize_stays_in_unit_interval(method):
    normalized = normalize(indicator_matrix(_indicators(30), IndexSpec()), method)
    assert normalized.min().min() >= 0.0
    assert normalized.max().max() <= 1.0


def test_constant_column_normalizes_to_zero_not_nan():
    matrix = pd.DataFrame({name: [0.5, 0.5, 0.5] for name in INDICATORS})
    assert normalize(matrix, "minmax").isna().sum().sum() == 0


def test_weights_must_sum_to_one():
    with pytest.raises(ValueError, match="sum"):
        IndexSpec(weights=(0.3, 0.3, 0.3, 0.3, 0.3))
    with pytest.raises(ValueError, match="5"):
        IndexSpec(weights=(0.5, 0.5))


def test_higher_values_rank_first():
    df = _indicators()
    dominant = df.index[0]
    columns = ["seismic_ao_g", "pop_5km", "river_distance_m", "magnitude_t", "state_score"]
    df.loc[dominant, columns] = [0.4, 1e6, 1.0, 1e9, 1.0]
    df.loc[df.index != dominant, columns] = [0.2, 1.0, 4_000.0, 1e3, 0.33]
    result = compute_index(df).set_index("deposit_id")
    assert result.loc["d0", "rank"] == 1
    assert result.loc["d0", "exposure_index"] == pytest.approx(100.0)


def test_water_indicator_closer_is_higher():
    df = _indicators(2)
    df["river_distance_m"] = [100.0, 3_000.0]
    matrix = indicator_matrix(df, IndexSpec())
    assert matrix.loc["d0", "water"] > matrix.loc["d1", "water"]


def test_geometric_penalizes_zero():
    normalized = pd.DataFrame([[1, 1, 1, 1, 0], [0.7] * 5], columns=list(INDICATORS), index=["A", "B"], dtype=float)
    arithmetic = aggregate(normalized, IndexSpec(aggregation="arithmetic"))
    geometric = aggregate(normalized, IndexSpec(aggregation="geometric"))
    assert arithmetic["A"] > arithmetic["B"]
    assert geometric["B"] > geometric["A"]
    assert geometric.between(0, 100).all()


def test_exposure_index_between_0_and_100():
    for aggregation in ("arithmetic", "geometric"):
        result = compute_index(_indicators(40), IndexSpec(aggregation=aggregation))
        assert result["exposure_index"].between(0, 100).all()


def test_imputed_magnitude_not_minimum():
    df = _indicators(6)
    df["deposit_type"] = "tranque"
    df.loc[0, "authorized_volume_m3"] = np.nan
    result = indicator_matrix(df, IndexSpec(magnitude_source="volume"))
    median_log = np.log1p(df["authorized_volume_m3"].dropna().median())
    assert result.loc["d0", "magnitude"] == pytest.approx(median_log)
    assert result.loc["d0", "magnitude"] > result["magnitude"].min()


def test_volume_imputation_falls_back_to_global_median_for_unknown_type():
    df = _indicators(6)
    df["deposit_type"] = [None] * 6
    df.loc[1, "authorized_volume_m3"] = 0.0
    result = indicator_matrix(df, IndexSpec(magnitude_source="volume"))
    positive = df.loc[df["authorized_volume_m3"] > 0, "authorized_volume_m3"]
    assert result.loc["d1", "magnitude"] == pytest.approx(np.log1p(positive.median()))


def test_ties_share_rank():
    df = _indicators(4)
    df.loc[:, ["seismic_ao_g", "pop_5km", "river_distance_m", "magnitude_t", "state_score"]] = [0.3, 100.0, 500.0, 1e5, 0.67]
    result = compute_index(df)
    assert result["rank"].tolist() == [1, 1, 1, 1]


def test_result_columns():
    result = compute_index(_indicators())
    assert list(result.columns) == ["deposit_id", "exposure_index", "rank", *INDICATORS]
    assert result["deposit_id"].is_unique


def test_pop_radius_selects_column():
    df = _indicators(3)
    df["pop_2km"], df["pop_5km"], df["pop_10km"] = [1.0, 2.0, 3.0], [10.0, 20.0, 30.0], [100.0, 200.0, 300.0]
    assert indicator_matrix(df, IndexSpec(pop_radius_km=10))["population"].tolist() == pytest.approx(np.log1p([100.0, 200.0, 300.0]))
