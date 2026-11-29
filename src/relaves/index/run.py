"""Runner de scoring: índice base + Monte Carlo + sensibilidad + casos de control, y snapshot local."""

from pathlib import Path

import pandas as pd

from relaves.config import PATHS
from relaves.index.clustering import spatial_clusters
from relaves.index.composite import compute_index
from relaves.index.uncertainty import drop_one_sensitivity, indicator_correlation, monte_carlo, sample_specs
from relaves.index.validation import control_case_report, render_validation_md

N_SCENARIOS = 1000


def run_scoring(indicators: pd.DataFrame) -> dict[str, pd.DataFrame]:
    index = compute_index(indicators)
    scenarios = monte_carlo(indicators, sample_specs(N_SCENARIOS))
    uncertainty = scenarios.drop(columns="base_rank")
    clusters = spatial_clusters(indicators.reset_index(drop=True)).rename("cluster_id")
    clusters.index = indicators["deposit_id"].to_numpy()
    exposure = index.merge(uncertainty, on="deposit_id").merge(clusters, left_on="deposit_id", right_index=True)
    return {
        "gold_exposure_index": exposure,
        "gold_index_sensitivity": drop_one_sensitivity(indicators),
        "gold_indicator_correlation": indicator_correlation(indicators).rename_axis("indicator").reset_index(),
        "gold_control_cases": control_case_report(index, scenarios),
    }


def export_snapshot(indicators: pd.DataFrame, quarantine: pd.DataFrame, results: dict[str, pd.DataFrame], snapshot_dir: Path) -> list[Path]:
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    frames = {"indicators": indicators, "exposure_index": results["gold_exposure_index"], "quarantine": quarantine}
    paths = []
    for name, frame in frames.items():
        frame = frame.copy()
        frame.attrs.clear()
        path = snapshot_dir / f"{name}.parquet"
        frame.to_parquet(path)
        paths.append(path)
    return paths


def main() -> None:
    snapshot = PATHS["snapshot"]
    indicators = pd.read_parquet(snapshot / "indicators.parquet")
    quarantine = pd.read_parquet(snapshot / "quarantine.parquet")
    results = run_scoring(indicators)
    export_snapshot(indicators, quarantine, results, snapshot)
    docs = Path(__file__).resolve().parents[3] / "docs" / "05_validacion.md"
    docs.write_text(render_validation_md(results["gold_control_cases"], n_ranked=len(indicators)))
    print(f"scored {len(indicators)} deposits -> {snapshot}; wrote {docs}")


if __name__ == "__main__":
    main()
