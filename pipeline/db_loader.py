from dataclasses import dataclass

import psycopg
from psycopg.rows import tuple_row

from pipeline.hl7_parser import parse_message
from pipeline.models import AppointmentMessage

INSERT_PATIENT = """
INSERT INTO dim_patient (patient_id, family_name, given_name, birth_date, sex)
VALUES (%(patient_id)s, %(family_name)s, %(given_name)s, %(birth_date)s, %(sex)s)
ON CONFLICT (patient_id) DO UPDATE SET
    family_name = COALESCE(EXCLUDED.family_name, dim_patient.family_name),
    given_name  = COALESCE(EXCLUDED.given_name, dim_patient.given_name),
    birth_date  = COALESCE(EXCLUDED.birth_date, dim_patient.birth_date),
    sex         = COALESCE(EXCLUDED.sex, dim_patient.sex),
    updated_at  = NOW()
"""

INSERT_PROVIDER = """
INSERT INTO dim_provider (provider_id, family_name, given_name, department)
VALUES (%(provider_id)s, %(family_name)s, %(given_name)s, %(department)s)
ON CONFLICT (provider_id) DO UPDATE SET
    family_name = COALESCE(EXCLUDED.family_name, dim_provider.family_name),
    given_name  = COALESCE(EXCLUDED.given_name, dim_provider.given_name),
    department  = COALESCE(EXCLUDED.department, dim_provider.department),
    updated_at  = NOW()
"""

INSERT_EVENT = """
INSERT INTO fact_appointment_events (
    message_id, appointment_id, trigger_event, event_type, message_datetime,
    start_datetime, duration_minutes, event_reason, source
)
VALUES (
    %(message_id)s, %(appointment_id)s, %(trigger_event)s, %(event_type)s, %(message_datetime)s,
    %(start_datetime)s, %(duration_minutes)s, %(event_reason)s, %(source)s
)
ON CONFLICT (message_id) DO NOTHING
"""

UPSERT_APPOINTMENT = """
INSERT INTO fact_appointments (
    appointment_id, patient_id, provider_id, department, room, status,
    start_datetime, end_datetime, duration_minutes, reason, appointment_type, service,
    last_trigger_event, last_message_id, last_message_datetime
)
VALUES (
    %(appointment_id)s, %(patient_id)s, %(provider_id)s, %(department)s, %(room)s, %(status)s,
    %(start_datetime)s, %(end_datetime)s, %(duration_minutes)s, %(reason)s, %(appointment_type)s, %(service)s,
    %(trigger_event)s, %(message_id)s, %(message_datetime)s
)
ON CONFLICT (appointment_id) DO UPDATE SET
    patient_id            = COALESCE(EXCLUDED.patient_id, fact_appointments.patient_id),
    provider_id           = COALESCE(EXCLUDED.provider_id, fact_appointments.provider_id),
    department            = COALESCE(EXCLUDED.department, fact_appointments.department),
    room                  = COALESCE(EXCLUDED.room, fact_appointments.room),
    status                = EXCLUDED.status,
    start_datetime        = EXCLUDED.start_datetime,
    end_datetime          = EXCLUDED.end_datetime,
    duration_minutes      = EXCLUDED.duration_minutes,
    reason                = EXCLUDED.reason,
    appointment_type      = EXCLUDED.appointment_type,
    service               = EXCLUDED.service,
    last_trigger_event    = EXCLUDED.last_trigger_event,
    last_message_id       = EXCLUDED.last_message_id,
    last_message_datetime = EXCLUDED.last_message_datetime,
    updated_at            = NOW()
WHERE EXCLUDED.last_message_datetime > fact_appointments.last_message_datetime
"""

INSERT_REJECTED = """
INSERT INTO rejected_messages (source, error, raw_message)
VALUES (%(source)s, %(error)s, %(raw_message)s)
ON CONFLICT (source) DO NOTHING
"""


@dataclass
class LoadResult:
    received: int = 0
    parsed: int = 0
    rejected: int = 0
    new_events: int = 0
    duplicates: int = 0


def _patient_row(message: AppointmentMessage) -> dict | None:
    patient = message.patient
    if patient is None or patient.patient_id is None:
        return None
    return {
        "patient_id": patient.patient_id,
        "family_name": patient.family_name,
        "given_name": patient.given_name,
        "birth_date": patient.birth_date,
        "sex": patient.sex,
    }


def _provider_row(message: AppointmentMessage) -> dict | None:
    if not message.providers:
        return None
    provider = message.providers[0]
    return {
        "provider_id": provider.provider_id,
        "family_name": provider.family_name,
        "given_name": provider.given_name,
        "department": message.location.department if message.location else None,
    }


def _event_row(message: AppointmentMessage, source: str) -> dict:
    appointment = message.appointment
    return {
        "message_id": message.message_id,
        "appointment_id": appointment.appointment_id,
        "trigger_event": message.trigger_event,
        "event_type": message.event_type,
        "message_datetime": message.message_datetime,
        "start_datetime": appointment.start_datetime,
        "duration_minutes": appointment.duration_minutes,
        "event_reason": appointment.event_reason,
        "source": source,
    }


def _appointment_row(message: AppointmentMessage) -> dict:
    appointment = message.appointment
    patient = _patient_row(message)
    provider = _provider_row(message)
    location = message.location
    return {
        "appointment_id": appointment.appointment_id,
        "patient_id": patient["patient_id"] if patient else None,
        "provider_id": provider["provider_id"] if provider else None,
        "department": location.department if location else None,
        "room": location.room if location else None,
        "status": appointment.status,
        "start_datetime": appointment.start_datetime,
        "end_datetime": appointment.end_datetime,
        "duration_minutes": appointment.duration_minutes,
        "reason": appointment.reason,
        "appointment_type": appointment.appointment_type,
        "service": appointment.service,
        "trigger_event": message.trigger_event,
        "message_id": message.message_id,
        "message_datetime": message.message_datetime,
    }


def _count(conn: psycopg.Connection, table: str) -> int:
    with conn.cursor(row_factory=tuple_row) as cur:
        return cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def load_messages(conn: psycopg.Connection, items: list[tuple[str, str]]) -> LoadResult:
    """Parse and load (source, raw) pairs in one transaction. Safe to re-run."""
    result = LoadResult(received=len(items))
    parsed: list[tuple[str, AppointmentMessage]] = []
    rejected: list[dict] = []

    for source, raw in items:
        try:
            parsed.append((source, parse_message(raw)))
        except ValueError as error:
            rejected.append({"source": source, "error": str(error), "raw_message": raw})

    result.parsed = len(parsed)
    result.rejected = len(rejected)

    patients = [row for _, message in parsed if (row := _patient_row(message))]
    providers = [row for _, message in parsed if (row := _provider_row(message))]
    events = [_event_row(message, source) for source, message in parsed]
    appointments = [_appointment_row(message) for _, message in parsed]

    with conn.transaction():
        events_before = _count(conn, "fact_appointment_events")
        with conn.cursor() as cur:
            if patients:
                cur.executemany(INSERT_PATIENT, patients)
            if providers:
                cur.executemany(INSERT_PROVIDER, providers)
            if events:
                cur.executemany(INSERT_EVENT, events)
            if appointments:
                cur.executemany(UPSERT_APPOINTMENT, appointments)
            if rejected:
                cur.executemany(INSERT_REJECTED, rejected)
        result.new_events = _count(conn, "fact_appointment_events") - events_before

    result.duplicates = result.parsed - result.new_events
    return result


def load_one(conn: psycopg.Connection, source: str, raw: str) -> LoadResult:
    return load_messages(conn, [(source, raw)])
