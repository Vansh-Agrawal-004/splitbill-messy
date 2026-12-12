from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.currency_utils import parse_amount
from app.db import get_group, insert_expense, list_expenses
from app.models import expense_payload
from app.notifications import format_summary
from app.settlement_engine import settle

router = APIRouter()


def _require_payload(payload):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Request body must be an object")
    return payload


def _require_payer(payload, members):
    payer = payload.get("payer")
    if not isinstance(payer, str) or not payer.strip():
        raise HTTPException(status_code=400, detail="Payer must be a group participant")
    payer = payer.strip()
    if payer not in members:
        raise HTTPException(status_code=400, detail="Payer must be a group participant")
    return payer


def _require_amount(payload):
    try:
        amount = parse_amount(payload.get("amount"))
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail="Amount must be a positive rupee string with two decimal places",
        ) from error
    return f"{amount:.2f}"


def _require_description(payload):
    description = payload.get("description") or ""
    if not isinstance(description, str):
        raise HTTPException(status_code=400, detail="Description must be a string")
    return description.strip()


def _require_participants(payload, members):
    chosen = payload.get("participants")
    if chosen is None:
        return list(members)
    if not isinstance(chosen, list) or len(chosen) == 0:
        raise HTTPException(status_code=400, detail="Participants must be a non-empty list")
    cleaned = []
    for person in chosen:
        if not isinstance(person, str) or person.strip() not in members:
            raise HTTPException(status_code=400, detail="Participants must be group members")
        if person.strip() in cleaned:
            raise HTTPException(status_code=400, detail="Participants must be unique")
        cleaned.append(person.strip())
    return cleaned


def _check_expense(payload, members):
    payload = _require_payload(payload)
    payer = _require_payer(payload, members)
    amount = _require_amount(payload)
    description = _require_description(payload)
    participants = _require_participants(payload, members)
    return payer, amount, description, participants


@router.post("/groups/{group_id}/expenses")
def post_expense(group_id: int, payload: dict):
    group = get_group(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    payer, amount, description, participants = _check_expense(payload, group["participants"])
    expense_id = insert_expense(group_id, payer, amount, description, participants)
    return JSONResponse(
        status_code=201,
        content=expense_payload(expense_id, payer, amount, description, participants),
    )


@router.get("/groups/{group_id}/settlement")
def read_settlement(group_id: int):
    group = get_group(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    expenses = list_expenses(group_id)
    return JSONResponse(content={"transfers": settle(expenses, group["participants"])})


@router.get("/groups/{group_id}/summary")
def read_summary(group_id: int):
    group = get_group(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    transfers = settle(list_expenses(group_id), group["participants"])
    return JSONResponse(content={"summary": format_summary(group["name"], transfers)})
