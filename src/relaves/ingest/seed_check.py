"""Validación de la semilla de zonificación sísmica NCh433 contra el catastro."""

import pandas as pd

from relaves.config import PATHS

SEED_PATH = PATHS["seeds"] / "nch433_zonas_comuna.csv"
VALID_ZONES = {1, 2, 3}
VALID_METHODS = {"tabla_4_1", "figura_4_1"}


def required_comunas(catastro: pd.DataFrame) -> pd.DataFrame:
    return catastro[["CUT_COM", "COMUNA"]].drop_duplicates().reset_index(drop=True)


def validate_seed(seed: pd.DataFrame, catastro: pd.DataFrame) -> list[str]:
    errors: list[str] = []
    duplicated = seed.loc[seed["cut_comuna"].duplicated(), "cut_comuna"].tolist()
    if duplicated:
        errors.append(f"duplicate cut_comuna in seed: {sorted(set(duplicated))}")
    missing = required_comunas(catastro).loc[lambda df: ~df["CUT_COM"].isin(seed["cut_comuna"])]
    errors.extend(f"comuna missing from seed: {row.CUT_COM} {row.COMUNA}" for row in missing.itertuples())
    bad_zone = seed.loc[~seed["seismic_zone"].isin(VALID_ZONES)]
    errors.extend(f"seismic_zone not in {sorted(VALID_ZONES)} for {row.cut_comuna}: {row.seismic_zone}" for row in bad_zone.itertuples())
    bad_method = seed.loc[~seed["source_method"].isin(VALID_METHODS)]
    errors.extend(f"source_method not valid for {row.cut_comuna}: {row.source_method}" for row in bad_method.itertuples())
    return errors
