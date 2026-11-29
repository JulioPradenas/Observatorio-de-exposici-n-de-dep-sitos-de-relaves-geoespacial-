import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def make_indicators():
    def build(n: int = 60, seed: int = 1) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        return pd.DataFrame(
            {
                "deposit_id": [f"d{i}" for i in range(n)],
                "deposit_type": [("tranque", "tranque", "deposito", "deposito", "tranque", None)[i % 6] for i in range(n)],
                "lat": rng.uniform(-33.0, -28.0, n),
                "lon": rng.uniform(-71.5, -69.5, n),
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

    return build
