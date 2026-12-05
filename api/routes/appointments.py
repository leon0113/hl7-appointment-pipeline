from datetime import date

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query

from api.deps import get_conn
from api.schemas import Status

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.get("")
def list_appointments(
    status: Status | None = None,
    provider_id: str | None = None,
    department: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    conn: psycopg.Connection = Depends(get_conn),
) -> dict:
    filters = []
    params: dict = {"limit": limit, "offset": offset}
    if status:
        filters.append("status = %(status)s")
        params["status"] = status
    if provider_id:
        filters.append("provider_id = %(provider_id)s")
        params["provider_id"] = provider_id
    if department:
        filters.append("department = %(department)s")
        params["department"] = department.upper()
    if date_from:
        filters.append("(start_datetime AT TIME ZONE 'Asia/Dhaka')::date >= %(date_from)s")
        params["date_from"] = date_from
    if date_to:
        filters.append("(start_datetime AT TIME ZONE 'Asia/Dhaka')::date <= %(date_to)s")
        params["date_to"] = date_to

    where = f"WHERE {' AND '.join(filters)}" if filters else ""
    total = conn.execute(f"SELECT COUNT(*) AS total FROM v_appointments {where}", params).fetchone()["total"]
    rows = conn.execute(
        f"SELECT * FROM v_appointments {where} ORDER BY start_datetime DESC LIMIT %(limit)s OFFSET %(offset)s",
        params,
    ).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": rows}


@router.get("/{appointment_id}")
def get_appointment(appointment_id: str, conn: psycopg.Connection = Depends(get_conn)) -> dict:
    appointment = conn.execute(
        "SELECT * FROM v_appointments WHERE appointment_id = %s", (appointment_id,)
    ).fetchone()
    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment not found")

    events = conn.execute(
        "SELECT message_id, trigger_event, event_type, message_datetime, start_datetime, duration_minutes, event_reason "
        "FROM fact_appointment_events WHERE appointment_id = %s ORDER BY message_datetime",
        (appointment_id,),
    ).fetchall()
    return {**appointment, "events": events}
