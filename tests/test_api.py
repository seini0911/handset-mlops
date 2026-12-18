import pytest
from conftest import KEY

HEADERS = {"X-API-Key": KEY}
NORMAL = {
    "price_ratio": 1.0,
    "days_since_import": 90,
    "sim_swaps_30d": 0,
    "subscribers_30d": 1,
    "imei_seen_count": 1,
    "luhn_valid": True,
    "tac_known": True,
    "importer_flagged": False,
    "channel": "official",
}
SUSPICIOUS = {
    **NORMAL,
    "price_ratio": 0.3,
    "days_since_import": 5,
    "sim_swaps_30d": 5,
    "imei_seen_count": 3,
    "luhn_valid": False,
    "channel": "informal",
}


def test_decisions(client):
    normal = client.post("/predict", json=NORMAL, headers=HEADERS).json()
    suspicious = client.post("/predict", json=SUSPICIOUS, headers=HEADERS).json()
    assert normal["decision"] == "accept"
    assert suspicious["decision"] == "review"
    assert suspicious["score"] > normal["score"]


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}])
def test_key_is_required(client, headers):
    assert client.post("/predict", json=NORMAL, headers=headers).status_code == 401


@pytest.mark.parametrize(
    "change", [{"price_ratio": -1}, {"channel": "unknown"}, {"extra_field": 1}]
)
def test_invalid_input_is_refused(client, change):
    response = client.post("/predict", json={**NORMAL, **change}, headers=HEADERS)
    assert response.status_code == 422


def test_metrics_use_route_names_not_raw_paths(client):
    client.get("/some/scanner/path")
    body = client.get("/metrics").text
    assert "handset_model_info" in body
    assert 'path="unmatched"' in body
    assert "scanner" not in body


def test_startup_fails_without_a_key(client, monkeypatch):
    from fastapi.testclient import TestClient

    from handset.api import app

    monkeypatch.delenv("HANDSET_API_KEY")
    with pytest.raises(RuntimeError), TestClient(app):
        pass
