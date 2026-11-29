import numpy as np
import pandas as pd

from relaves.index.clustering import spatial_clusters


def _blob(center: tuple[float, float], n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"lat": rng.normal(center[0], 0.05, n), "lon": rng.normal(center[1], 0.05, n)})


def test_two_blobs_two_clusters():
    df = pd.concat([_blob((-30.0, -70.5), 20, 1), _blob((-33.0, -70.8), 20, 2)], ignore_index=True)
    labels = spatial_clusters(df)
    assert set(labels[labels >= 0]) == {0, 1}
    assert labels.iloc[:20].nunique() == 1
    assert labels.iloc[20:].nunique() == 1
    assert labels.iloc[0] != labels.iloc[20]


def test_isolated_points_are_noise():
    df = pd.concat([_blob((-30.0, -70.5), 20, 1), pd.DataFrame({"lat": [-40.0, -22.0], "lon": [-72.0, -69.0]})], ignore_index=True)
    labels = spatial_clusters(df)
    assert (labels.iloc[-2:] == -1).all()


def test_index_is_preserved():
    df = _blob((-30.0, -70.5), 10, 3)
    df.index = range(100, 110)
    assert spatial_clusters(df).index.tolist() == list(range(100, 110))
