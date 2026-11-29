import pandas as pd

from relaves.index.run import export_snapshot, run_scoring


def test_run_scoring_outputs(make_indicators):
    results = run_scoring(make_indicators(30))
    assert set(results) == {"gold_exposure_index", "gold_index_sensitivity", "gold_indicator_correlation", "gold_control_cases"}
    index = results["gold_exposure_index"]
    assert len(index) == 30
    expected = {"deposit_id", "exposure_index", "rank", "median_rank", "p05_rank", "p95_rank", "share_top50", "cluster_id"}
    assert expected <= set(index.columns)
    assert index["deposit_id"].is_unique
    assert len(results["gold_index_sensitivity"]) == 5
    assert results["gold_indicator_correlation"].shape == (5, 6)
    assert results["gold_control_cases"]["present"].sum() == 0


def test_run_scoring_is_deterministic(make_indicators):
    df = make_indicators(30)
    pd.testing.assert_frame_equal(run_scoring(df)["gold_exposure_index"], run_scoring(df)["gold_exposure_index"])


def test_export_snapshot_writes_three_parquet(make_indicators, tmp_path):
    indicators = make_indicators(30)
    quarantine = pd.DataFrame({"deposit_id": ["x1"], "exclusion_reason": ["eliminado"]})
    paths = export_snapshot(indicators, quarantine, run_scoring(indicators), tmp_path)
    assert sorted(path.name for path in paths) == ["exposure_index.parquet", "indicators.parquet", "quarantine.parquet"]
    assert len(pd.read_parquet(tmp_path / "exposure_index.parquet")) == 30
    assert pd.read_parquet(tmp_path / "quarantine.parquet")["exclusion_reason"].tolist() == ["eliminado"]
