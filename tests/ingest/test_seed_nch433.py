import pandas as pd
import pytest

from relaves.config import PATHS
from relaves.ingest.seed_check import required_comunas, validate_seed

SEED_PATH = PATHS["seeds"] / "nch433_zonas_comuna.csv"


def _catastro(*pairs: tuple[str, str]) -> pd.DataFrame:
    return pd.DataFrame(pairs, columns=["CUT_COM", "COMUNA"]).assign(ID=lambda df: range(len(df)))


def _seed(*rows: tuple[str, str, int, str]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["cut_comuna", "comuna", "seismic_zone", "source_method"])


def test_required_comunas_returns_unique_pairs():
    catastro = _catastro(("07107", "Pencahue"), ("07107", "Pencahue"), ("05506", "Nogales"))
    assert required_comunas(catastro).sort_values("CUT_COM")["CUT_COM"].tolist() == ["05506", "07107"]


def test_validate_seed_reports_missing_comuna():
    catastro = _catastro(("07107", "Pencahue"), ("05506", "Nogales"))
    seed = _seed(("05506", "Nogales", 3, "tabla_4_1"))
    errors = validate_seed(seed, catastro)
    assert len(errors) == 1
    assert "07107" in errors[0]


def test_validate_seed_rejects_zone_4():
    catastro = _catastro(("05506", "Nogales"))
    errors = validate_seed(_seed(("05506", "Nogales", 4, "tabla_4_1")), catastro)
    assert any("seismic_zone" in error for error in errors)


def test_validate_seed_rejects_unknown_source_method():
    catastro = _catastro(("05506", "Nogales"))
    errors = validate_seed(_seed(("05506", "Nogales", 3, "wikipedia")), catastro)
    assert any("source_method" in error for error in errors)


def test_validate_seed_rejects_duplicate_comuna():
    catastro = _catastro(("05506", "Nogales"))
    seed = _seed(("05506", "Nogales", 3, "tabla_4_1"), ("05506", "Nogales", 2, "tabla_4_1"))
    assert any("duplicate" in error for error in validate_seed(seed, catastro))


def test_validate_seed_ok():
    catastro = _catastro(("05506", "Nogales"))
    assert validate_seed(_seed(("05506", "Nogales", 3, "tabla_4_1")), catastro) == []


def test_seed_control_cases_are_zone_3():
    seed = pd.read_csv(SEED_PATH, dtype={"cut_comuna": str}).set_index("cut_comuna")
    assert seed.loc["07107", "seismic_zone"] == 3  # Pencahue, Las Palmas
    assert seed.loc["05506", "seismic_zone"] == 3  # Nogales, El Cobre


def test_seed_method_matches_region():
    seed = pd.read_csv(SEED_PATH, dtype={"cut_comuna": str})
    region = seed["cut_comuna"].str[:2]
    by_figure = region.isin(["01", "02", "03", "11"])
    assert (seed.loc[by_figure, "source_method"] == "figura_4_1").all()
    assert (seed.loc[~by_figure, "source_method"] == "tabla_4_1").all()


@pytest.mark.data
def test_real_seed_covers_catastro():
    raw = sorted((PATHS["raw"] / "catastro").glob("run_date=*/catastro.parquet"))
    if not raw:
        pytest.skip("no raw catastro under data/raw")
    catastro = pd.read_parquet(raw[-1], columns=["ID", "CUT_COM", "COMUNA"])
    seed = pd.read_csv(SEED_PATH, dtype={"cut_comuna": str})
    assert validate_seed(seed, catastro) == []
    assert len(required_comunas(catastro)) == 70
