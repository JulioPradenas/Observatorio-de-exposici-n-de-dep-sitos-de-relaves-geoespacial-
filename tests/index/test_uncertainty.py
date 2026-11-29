import numpy as np
import pandas as pd
import pytest

from relaves.index.composite import INDICATORS, IndexSpec
from relaves.index.uncertainty import drop_one_sensitivity, indicator_correlation, monte_carlo, sample_specs


def test_first_spec_is_base():
    assert sample_specs(5)[0] == IndexSpec()


def test_sample_specs_size_and_validity():
    specs = sample_specs(200)
    assert len(specs) == 200
    assert all(abs(sum(spec.weights) - 1) < 1e-9 for spec in specs)
    assert {spec.normalization for spec in specs} == {"minmax", "zscore", "rank"}
    assert {spec.aggregation for spec in specs} == {"arithmetic", "geometric"}
    assert {spec.pop_radius_km for spec in specs} == {2, 5, 10}
    assert {spec.river_decay_m for spec in specs} == {2000.0, 5000.0, 10000.0}
    assert {spec.magnitude_source for spec in specs} == {"tonnage", "volume"}


def test_reproducible_with_seed():
    assert sample_specs(50, seed=7) == sample_specs(50, seed=7)
    assert sample_specs(50, seed=7) != sample_specs(50, seed=8)


def test_degenerate_space_collapses(make_indicators):
    result = monte_carlo(make_indicators(), [IndexSpec()] * 10)
    assert (result["p05_rank"] == result["base_rank"]).all()
    assert (result["p95_rank"] == result["base_rank"]).all()
    assert (result["median_rank"] == result["base_rank"]).all()


def test_monte_carlo_columns_and_bounds(make_indicators):
    df = make_indicators(80)
    result = monte_carlo(df, sample_specs(100))
    assert list(result.columns) == ["deposit_id", "base_rank", "median_rank", "p05_rank", "p95_rank", "share_top50"]
    assert len(result) == 80
    assert result["share_top50"].between(0, 1).all()
    assert (result["p05_rank"] <= result["median_rank"]).all()
    assert (result["median_rank"] <= result["p95_rank"]).all()
    assert result["p05_rank"].min() >= 1
    assert result["p95_rank"].max() <= 80


def test_share_top50_in_unit_interval(make_indicators):
    result = monte_carlo(make_indicators(120), sample_specs(50))
    assert result["share_top50"].between(0, 1).all()
    assert result["share_top50"].gt(0).any()


def test_monte_carlo_is_reproducible(make_indicators):
    df = make_indicators()
    pd.testing.assert_frame_equal(monte_carlo(df, sample_specs(40)), monte_carlo(df, sample_specs(40)))


def test_drop_one_returns_five_rows(make_indicators):
    result = drop_one_sensitivity(make_indicators())
    assert list(result.columns) == ["dropped_indicator", "spearman_vs_base"]
    assert result["dropped_indicator"].tolist() == list(INDICATORS)
    assert result["spearman_vs_base"].between(-1, 1).all()


def test_drop_one_of_dominant_indicator_lowers_correlation(make_indicators):
    df = make_indicators(100)
    df["state_score"] = df["state_score"] * 0 + np.linspace(0.1, 1.0, 100)
    result = drop_one_sensitivity(df).set_index("dropped_indicator")["spearman_vs_base"]
    assert result["state"] < 1.0


def test_indicator_correlation_shape(make_indicators):
    corr = indicator_correlation(make_indicators())
    assert corr.shape == (5, 5)
    assert list(corr.columns) == list(INDICATORS)
    assert np.allclose(np.diag(corr), 1.0)
    assert pytest.approx(corr.to_numpy()) == corr.to_numpy().T
