import numpy as np

from relaves.index.composite import INDICATORS, compute_index
from relaves.index.uncertainty import monte_carlo, sample_specs
from relaves.index.validation import control_case_report, render_validation_md

CASES = {"d0": "Las Palmas 2010", "d1": "El Cobre 1965", "missing": "Caso sin registro"}


def _scored(make_indicators, n: int = 100):
    df = make_indicators(n)
    index_df = compute_index(df)
    return index_df, monte_carlo(df, sample_specs(50))


def test_missing_control_case_flagged(make_indicators):
    index_df, mc_df = _scored(make_indicators)
    report = control_case_report(index_df, mc_df, CASES).set_index("deposit_id")
    assert not report.loc["missing", "present"]
    assert np.isnan(report.loc["missing", "base_rank"])
    assert np.isnan(report.loc["missing", "percentile"])
    assert report.loc[["d0", "d1"], "present"].all()


def test_report_columns(make_indicators):
    index_df, mc_df = _scored(make_indicators)
    report = control_case_report(index_df, mc_df, CASES)
    assert list(report.columns)[:7] == ["deposit_id", "event", "present", "base_rank", "percentile", "p05_rank", "p95_rank"]
    assert set(INDICATORS) <= set(report.columns)
    assert report["deposit_id"].tolist() == list(CASES)


def test_percentile_top_is_high(make_indicators):
    index_df, mc_df = _scored(make_indicators, n=100)
    top = index_df.loc[index_df["rank"] == 1, "deposit_id"].iloc[0]
    bottom = index_df.loc[index_df["rank"].idxmax(), "deposit_id"]
    report = control_case_report(index_df, mc_df, {top: "top", bottom: "bottom"}).set_index("deposit_id")
    assert report.loc[top, "percentile"] >= 99
    assert report.loc[bottom, "percentile"] <= 1


def test_markdown_mentions_each_case(make_indicators):
    index_df, mc_df = _scored(make_indicators)
    markdown = render_validation_md(control_case_report(index_df, mc_df, CASES), n_ranked=len(index_df))
    for event in CASES.values():
        assert event in markdown
    assert "no está en el ranking" in markdown


def test_markdown_states_limits_and_avoids_forbidden_phrase(make_indicators):
    index_df, mc_df = _scored(make_indicators)
    markdown = render_validation_md(control_case_report(index_df, mc_df, CASES), n_ranked=len(index_df))
    assert "licuefacción" in markdown
    assert "exposición actual" in markdown
    assert "riesgo de falla" not in markdown.lower()
