import os

from fastapi.testclient import TestClient

from app.db import list_expenses
from app.main import create_app


def _settlement_for(client, participants, amount):
    created = client.post("/groups", json={"name": "Dinner", "participants": participants})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": participants[-1],
            "amount": amount,
            "description": "dinner",
            "participants": participants,
        },
    )
    assert response.status_code == 201
    return client.get(f"/groups/{group_id}/settlement").json()["transfers"]


def test_stores_an_expense(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"
    summary = client.get(f"/groups/{group_id}/summary")
    assert summary.status_code == 200
    assert summary.json()["summary"] == "Trip | Dev pays Asha Rs 25.00"


def test_settlement_allocates_leftover_whole_rupees_in_participant_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    assert _settlement_for(client, ["Dev", "Rhea", "Asha"], "100.00") == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]
    assert _settlement_for(client, ["Rhea", "Dev", "Asha"], "100.00") == [
        {"from": "Rhea", "to": "Asha", "amount": "34.00"},
        {"from": "Dev", "to": "Asha", "amount": "33.00"},
    ]


def test_settlement_preserves_paise_amounts(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    transfers = _settlement_for(client, ["Dev", "Rhea", "Asha"], "100.50")

    assert transfers == [
        {"from": "Dev", "to": "Asha", "amount": "34.50"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]
    assert sum(int(transfer["amount"].replace(".", "")) for transfer in transfers) == 6750


def test_invalid_expenses_return_400(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Dinner", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    invalid_expenses = [
        {"payer": "", "amount": "10.00", "description": "test"},
        {"payer": 12, "amount": "10.00", "description": "test"},
        {"payer": "Unknown", "amount": "10.00", "description": "test"},
        {"payer": "Asha", "amount": "10.00", "description": ["not a string"]},
        {"payer": "Asha", "amount": "10.00", "description": "test", "participants": []},
        {"payer": "Asha", "amount": "10.00", "description": "test", "participants": "Asha"},
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "test",
            "participants": ["Unknown"],
        },
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "test",
            "participants": [1],
        },
        {
            "payer": "Asha",
            "amount": "10.00",
            "description": "test",
            "participants": ["Asha", "Asha"],
        },
    ]

    for payload in invalid_expenses:
        response = client.post(f"/groups/{group_id}/expenses", json=payload)
        assert response.status_code == 400


def test_amounts_must_be_positive_strings_with_two_decimal_places(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Dinner", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    invalid_amounts = [
        "100",
        "100.0",
        "100.000",
        "₹100.00",
        "0.00",
        "-1.00",
        "NaN",
        "not-money",
        100.0,
    ]

    for amount in invalid_amounts:
        response = client.post(
            f"/groups/{group_id}/expenses",
            json={"payer": "Asha", "amount": amount, "description": "test"},
        )
        assert response.status_code == 400

    valid = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "100.00", "description": "test"},
    )
    assert valid.status_code == 201
    assert valid.json()["amount"] == "100.00"


def test_missing_group_expense_routes_return_404(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())

    expense = client.post(
        "/groups/999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "test"},
    )
    settlement = client.get("/groups/999/settlement")
    summary = client.get("/groups/999/summary")

    assert expense.status_code == 404
    assert settlement.status_code == 404
    assert summary.status_code == 404


def test_expense_text_with_apostrophes_is_stored(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    group = client.post(
        "/groups",
        json={"name": "Dinner", "participants": ["O'Brien", "Asha"]},
    ).json()

    response = client.post(
        f"/groups/{group['id']}/expenses",
        json={
            "payer": "O'Brien",
            "amount": "10.00",
            "description": "O'Brien's meal",
            "participants": ["O'Brien", "Asha"],
        },
    )

    assert response.status_code == 201
    stored = list_expenses(group["id"])[0]
    assert stored["payer"] == "O'Brien"
    assert stored["description"] == "O'Brien's meal"
    assert stored["participants"] == ["O'Brien", "Asha"]
