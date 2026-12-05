from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_parse_returns_structured_json(s12_raw):
    response = client.post("/parse", json={"message": s12_raw})

    assert response.status_code == 200
    body = response.json()
    assert body["message_id"] == "MSG00101"
    assert body["appointment"]["appointment_id"] == "APT3001"
    assert body["appointment"]["start_datetime"] == "2026-04-15T11:00:00+06:00"


def test_parse_rejects_malformed_message():
    response = client.post("/parse", json={"message": "NOT HL7"})

    assert response.status_code == 422
    assert "MSH" in response.json()["detail"]


def test_parse_requires_message_field():
    response = client.post("/parse", json={})
    assert response.status_code == 422
