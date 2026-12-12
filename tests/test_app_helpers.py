import pytest
from fastapi import HTTPException

from app import ledger
from app.config import currency_label, database_path
from app.models import expense_payload, group_payload, transfer_payload
from app.notifications import format_summary
from app.routes_expenses import _check_expense
from app.routes_groups import _require_name


def test_config_defaults_and_environment_overrides(monkeypatch, tmp_path):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert database_path() == "splitbill.db"
    assert currency_label() == "Rs"

    custom_path = str(tmp_path / "custom.db")
    monkeypatch.setenv("SPLITBILL_DB", custom_path)
    monkeypatch.setenv("SPLITBILL_CURRENCY", "₹")
    assert database_path() == custom_path
    assert currency_label() == "₹"


def test_payload_helpers_return_api_shapes():
    assert group_payload(1, "Dinner", ["Asha"]) == {
        "id": 1,
        "name": "Dinner",
        "participants": ["Asha"],
    }
    assert expense_payload(2, "Asha", "10.00", "Lunch", ["Asha"]) == {
        "id": 2,
        "payer": "Asha",
        "amount": "10.00",
        "description": "Lunch",
        "participants": ["Asha"],
    }
    assert transfer_payload("Dev", "Asha", "10.00") == {
        "from": "Dev",
        "to": "Asha",
        "amount": "10.00",
    }


def test_format_summary_with_and_without_transfers(monkeypatch):
    monkeypatch.delenv("CURRENCY", raising=False)
    assert format_summary("Dinner", []) == "Dinner is settled"
    assert format_summary(
        "Dinner", [{"from": "Dev", "to": "Asha", "amount": "10.00"}]
    ) == "Dinner | Dev pays Asha Rs 10.00"

    monkeypatch.setenv("CURRENCY", "₹")
    assert format_summary(
        "Dinner", [{"from": "Dev", "to": "Asha", "amount": "10.00"}]
    ) == "Dinner | Dev pays Asha ₹ 10.00"


def test_group_validation_rejects_non_object_payload():
    with pytest.raises(HTTPException) as error:
        _require_name(["Dinner", ["Asha"]])

    assert error.value.status_code == 400


def test_expense_validation_rejects_non_object_payload():
    with pytest.raises(HTTPException) as error:
        _check_expense(["Asha", "10.00"], ["Asha"])

    assert error.value.status_code == 400


def test_ledger_rejects_unbalanced_entries(monkeypatch):
    monkeypatch.setattr(ledger, "_shares", lambda _journal, _total, _people: [0])

    with pytest.raises(RuntimeError, match="ledger does not balance"):
        ledger.net_balances(
            [{"participants": ["Asha"], "amount": "10.00", "payer": "Dev"}]
        )
