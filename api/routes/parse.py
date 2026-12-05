from datetime import datetime, timezone
from uuid import uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from api.deps import get_conn
from api.schemas import HL7Payload, LoadResponse
from pipeline.db_loader import load_one
from pipeline.hl7_parser import parse_message

router = APIRouter(tags=["Parse"])


@router.post("/parse")
def parse(payload: HL7Payload) -> dict:
    try:
        return parse_message(payload.message).to_dict()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/parse-and-load", response_model=LoadResponse)
def parse_and_load(payload: HL7Payload, conn: psycopg.Connection = Depends(get_conn)) -> LoadResponse:
    source = f"api-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid4().hex[:8]}"
    result = load_one(conn, source, payload.message)

    if result.rejected:
        raise HTTPException(status_code=422, detail=_rejection_reason(conn, source))

    message = parse_message(payload.message)
    return LoadResponse(
        status="loaded" if result.new_events else "duplicate",
        message_id=message.message_id,
        appointment_id=message.appointment.appointment_id,
        event_type=message.event_type,
        appointment_status=message.appointment.status,
    )


def _rejection_reason(conn: psycopg.Connection, source: str) -> str:
    row = conn.execute("SELECT error FROM rejected_messages WHERE source = %s", (source,)).fetchone()
    return row["error"] if row else "Message rejected"
