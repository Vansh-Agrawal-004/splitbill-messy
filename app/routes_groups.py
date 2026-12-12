from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.db import get_group, insert_group
from app.models import group_payload

router = APIRouter()


def _require_name(payload):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Request body must be an object")
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise HTTPException(status_code=400, detail="Group name must not be empty")
    people = payload.get("participants")
    if not isinstance(people, list) or len(people) == 0:
        raise HTTPException(status_code=400, detail="Participants must be a non-empty list")
    cleaned = []
    for person in people:
        if not isinstance(person, str) or not person.strip():
            raise HTTPException(status_code=400, detail="Participant names must not be empty")
        if person.strip() in cleaned:
            raise HTTPException(status_code=400, detail="Participants must be unique")
        cleaned.append(person.strip())
    return name.strip(), cleaned


@router.post("/groups")
def post_group(payload: dict):
    name, participants = _require_name(payload)
    group_id = insert_group(name, participants)
    return JSONResponse(status_code=201, content=group_payload(group_id, name, participants))


@router.get("/groups/{group_id}")
def read_group(group_id: int):
    group = get_group(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return JSONResponse(content=group)
