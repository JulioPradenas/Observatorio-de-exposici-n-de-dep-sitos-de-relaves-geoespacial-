import pytest
from fastapi.testclient import TestClient

from relaves.api.main import app, load_store


@pytest.fixture
def client(snapshot_dir, monkeypatch):
    monkeypatch.setenv("SNAPSHOT_DIR", str(snapshot_dir))
    for name in ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_CLIENT_ID", "DATABRICKS_RUNTIME_VERSION"):
        monkeypatch.delenv(name, raising=False)
    load_store.cache_clear()
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_list_sorted_by_rank(client):
    body = client.get("/depositos", params={"limit": 10}).json()
    assert len(body) == 10
    assert [row["rank"] for row in body] == sorted(row["rank"] for row in body)
    expected = {"deposit_id", "facility_name", "company_name", "region", "state", "exposure_index", "rank", "p05_rank", "p95_rank"}
    assert set(body[0]) == expected


def test_list_default_limit_is_50(client):
    assert len(client.get("/depositos").json()) == 40


def test_filter_by_region_and_state(client):
    by_region = client.get("/depositos", params={"region": "maule"}).json()
    assert [row["deposit_id"] for row in by_region] == ["0374-7C"]
    by_state = client.get("/depositos", params={"state": "abandonado"}).json()
    assert [row["deposit_id"] for row in by_state] == ["0694-5C"]


def test_limit_validation(client):
    assert client.get("/depositos", params={"limit": 0}).status_code == 422
    assert client.get("/depositos", params={"limit": 5000}).status_code == 422


def test_exposicion_known_id(client):
    body = client.get("/deposito/0374-7C/exposicion").json()
    assert body["ranked"] is True
    assert body["exclusion_reason"] is None
    assert body["magnitude_imputed"] is False
    assert set(body["indicators"]) == {"seismic", "population", "water", "magnitude", "state"}
    assert {"p05_rank", "p95_rank", "median_rank"} <= set(body["interval"])
    assert 0 <= body["exposure_index"] <= 100


def test_exposicion_reports_imputed_magnitude(client):
    assert client.get("/deposito/x3/exposicion").json()["magnitude_imputed"] is True


def test_excluded_deposit_returns_200_unranked(client):
    response = client.get("/deposito/0999-9X/exposicion")
    assert response.status_code == 200
    assert response.json() == {"deposit_id": "0999-9X", "ranked": False, "exclusion_reason": "eliminado"}


def test_unknown_id_404(client):
    assert client.get("/deposito/nope/exposicion").status_code == 404
    assert client.get("/deposito/nope/ficha").status_code == 404


def test_ficha_is_markdown(client):
    response = client.get("/deposito/0694-5C/ficha")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "# Ficha de exposición: EL COBRE" in response.text
    assert "riesgo de falla" not in response.text.lower()


def test_ficha_for_excluded_deposit(client):
    response = client.get("/deposito/0999-9X/ficha")
    assert response.status_code == 200
    assert "excluido del ranking" in response.text.lower()


def test_json_has_no_nan(client):
    response = client.get("/depositos", params={"limit": 40})
    assert "NaN" not in response.text
