from relaves.config import CATASTRO_FIELDS, CONTROL_CASES, PATHS


def test_catastro_fields_count():
    assert len(CATASTRO_FIELDS) == 32
    assert "TONELAJE_A" in CATASTRO_FIELDS
    assert "ESTADO_INS" in CATASTRO_FIELDS


def test_control_cases_ids():
    assert set(CONTROL_CASES) == {"0374-7C", "0694-5C", "0695-5C", "0696-5C"}


def test_paths_under_data():
    for path in PATHS.values():
        assert "data" in path.parts
