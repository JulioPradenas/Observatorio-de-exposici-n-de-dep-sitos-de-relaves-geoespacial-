import pandas as pd
import pytest

from relaves.index.run import export_snapshot, run_scoring


@pytest.fixture(scope="session")
def snapshot_dir(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("snapshot")
    n = 40
    indicators = pd.DataFrame(
        {
            "deposit_id": ["0374-7C", "0694-5C", *[f"x{i}" for i in range(n - 2)]],
            "company_name": ["Compañía Minera Demo"] * n,
            "company_rut": ["76.000.000-0", None, *["76.111.111-1"] * (n - 2)],
            "facility_name": ["LAS PALMAS", "EL COBRE", *[f"FAENA {i}" for i in range(n - 2)]],
            "region": ["Maule", "Valparaíso", *["Coquimbo"] * (n - 2)],
            "comuna": ["Pencahue", "Nogales", *["Ovalle"] * (n - 2)],
            "cut_comuna": ["07107", "05506", *["04301"] * (n - 2)],
            "deposit_type": ["TRANQUE", None, *["DEPOSITO"] * (n - 2)],
            "construction_method": ["AGUAS ARRIBA", None, *["CICLONADO"] * (n - 2)],
            "state": ["INACTIVO", "ABANDONADO", *["ACTIVO"] * (n - 2)],
            "lat": [-35.3, -32.7, *[-30.0 + i * 0.05 for i in range(n - 2)]],
            "lon": [-71.8, -71.1, *[-70.8 + i * 0.01 for i in range(n - 2)]],
            "h3_r7": ["87b2c3620ffffff"] * n,
            "seismic_zone": [3] * n,
            "seismic_ao_g": [0.4] * n,
            "pop_2km": [13.3, 384.9, *[100.0 + i for i in range(n - 2)]],
            "pop_5km": [151.4, 1654.6, *[1000.0 + 10 * i for i in range(n - 2)]],
            "pop_10km": [1805.7, 19994.8, *[5000.0 + 50 * i for i in range(n - 2)]],
            "river_distance_m": [227.6, 139.8, *[300.0 + 20 * i for i in range(n - 2)]],
            "authorized_tonnage_t": [307680.0, 3525000.0, *[1e5 + 1e3 * i for i in range(n - 2)]],
            "authorized_volume_m3": [0.0, 2.0e6, *[1e5] * (n - 2)],
            "current_volume_m3": [0.0] * n,
            "magnitude_t": [307680.0, 3525000.0, *[1e5 + 1e3 * i for i in range(n - 2)]],
            "magnitude_imputed": [False, False, *[True] * (n - 2)],
            "state_score": [0.67, 1.0, *[0.33] * (n - 2)],
            "quakes_m6_100km": [10, 30, *[20] * (n - 2)],
        }
    )
    quarantine = pd.DataFrame({"deposit_id": ["0999-9X"], "exclusion_reason": ["eliminado"]})
    export_snapshot(indicators, quarantine, run_scoring(indicators), tmp_path)
    return tmp_path
