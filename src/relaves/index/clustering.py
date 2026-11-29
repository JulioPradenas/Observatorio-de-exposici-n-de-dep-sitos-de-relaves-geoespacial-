"""Agrupamiento espacial de depósitos (HDBSCAN con distancia haversine)."""

import numpy as np
import pandas as pd
from sklearn.cluster import HDBSCAN


def spatial_clusters(df: pd.DataFrame, min_cluster_size: int = 5) -> pd.Series:
    coordinates = np.radians(df[["lat", "lon"]].to_numpy())
    labels = HDBSCAN(min_cluster_size=min_cluster_size, metric="haversine", copy=True).fit_predict(coordinates)
    return pd.Series(labels, index=df.index, name="cluster_id")
