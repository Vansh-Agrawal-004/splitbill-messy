import os

from fastapi.testclient import TestClient

from app.main import create_app


def test_creates_a_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def test_invalid_group_requests_return_400(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    blank_name = client.post("/groups", json={"name": " ", "participants": ["Asha"]})
    blank_participant = client.post("/groups", json={"name": "Dinner", "participants": [" "]})
    missing_participants = client.post("/groups", json={"name": "Dinner"})
    empty_participants = client.post(
        "/groups", json={"name": "Dinner", "participants": []}
    )
    duplicate_participants = client.post(
        "/groups", json={"name": "Dinner", "participants": ["Asha", "Asha"]}
    )

    assert blank_name.status_code == 400
    assert blank_participant.status_code == 400
    assert missing_participants.status_code == 400
    assert empty_participants.status_code == 400
    assert duplicate_participants.status_code == 400


def test_missing_group_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    response = client.get("/groups/999")

    assert response.status_code == 404


def test_group_names_and_participants_with_apostrophes_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    created = client.post(
        "/groups",
        json={"name": "O'Brien's dinner", "participants": ["O'Brien", "Asha"]},
    )
    group_id = created.json()["id"]
    retrieved = client.get(f"/groups/{group_id}")

    assert created.status_code == 201
    assert retrieved.status_code == 200
    assert retrieved.json() == {
        "id": group_id,
        "name": "O'Brien's dinner",
        "participants": ["O'Brien", "Asha"],
    }
