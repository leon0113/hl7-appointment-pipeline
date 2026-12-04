import re
from datetime import date, datetime, timedelta, timezone

from pipeline.models import (
    Appointment,
    AppointmentMessage,
    Encoding,
    Location,
    MessageHeader,
    Patient,
    Provider,
    SegmentedMessage,
)

SEGMENT_ID_PATTERN = re.compile(r"[A-Z][A-Z0-9]{2}")
DATETIME_PATTERN = re.compile(
    r"(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?(?:\.\d{1,4})?([+-]\d{4})?"
)

EVENT_TYPE_BY_TRIGGER = {
    "S12": "BOOKED",
    "S13": "RESCHEDULED",
    "S14": "MODIFIED",
    "S15": "CANCELLED",
    "S17": "DELETED",
    "S26": "NO_SHOW",
}
STATUS_BY_TRIGGER = {
    "S12": "SCHEDULED",
    "S13": "SCHEDULED",
    "S14": "SCHEDULED",
    "S15": "CANCELLED",
    "S17": "DELETED",
    "S26": "NO_SHOW",
}
MINUTES_PER_UNIT = {"MIN": 1, "MINUTES": 1, "H": 60, "HR": 60, "HOURS": 60}
PREFERRED_PATIENT_ID_TYPE = "MR"


# Segmentation

def split_segments(raw: str) -> list[str]:
    if not raw or not raw.strip():
        raise ValueError("Empty message")

    normalized = raw.lstrip("﻿").replace("\r\n", "\r").replace("\n", "\r")
    return [segment.strip() for segment in normalized.split("\r") if segment.strip()]


def group_segments(segments: list[str], field_separator: str = "|") -> dict[str, list[list[str]]]:
    if not segments[0].startswith("MSH"):
        raise ValueError("Message must start with an MSH segment")

    grouped: dict[str, list[list[str]]] = {}
    for segment in segments:
        fields = segment.split(field_separator)
        segment_id = fields[0]
        if not SEGMENT_ID_PATTERN.fullmatch(segment_id):
            raise ValueError(f"Invalid segment ID: {segment_id!r}")
        grouped.setdefault(segment_id, []).append(fields)
    return grouped


def first_segment(grouped: dict[str, list[list[str]]], segment_id: str) -> list[str] | None:
    occurrences = grouped.get(segment_id)
    return occurrences[0] if occurrences else None


# Encoding and header

def read_encoding(first_segment_text: str) -> Encoding:
    if not first_segment_text.startswith("MSH"):
        raise ValueError("Message must start with an MSH segment")
    if len(first_segment_text) < 8:
        raise ValueError("MSH segment is too short to contain encoding characters")

    field = first_segment_text[3]
    encoding_chars = first_segment_text[4:].split(field, 1)[0]
    if len(encoding_chars) < 4:
        raise ValueError(f"Invalid encoding characters: {encoding_chars!r}")

    component, repetition, escape, subcomponent = encoding_chars[:4]
    if len({field, component, repetition, escape, subcomponent}) < 5:
        raise ValueError(f"Encoding characters must be distinct: {field + encoding_chars!r}")

    return Encoding(field, component, repetition, escape, subcomponent)


def _value_at(values: list[str], index: int) -> str | None:
    if 0 <= index < len(values) and values[index]:
        return values[index]
    return None


def msh_field(msh: list[str], number: int) -> str | None:
    if number < 2:
        raise ValueError("MSH-1 is the field separator; use Encoding.field instead")
    return _value_at(msh, number - 1)


def parse_header(msh: list[str], encoding: Encoding) -> MessageHeader:
    message_type = (msh_field(msh, 9) or "").split(encoding.component)
    message_datetime = msh_field(msh, 7)
    message_code = _value_at(message_type, 0)
    trigger_event = _value_at(message_type, 1)
    control_id = msh_field(msh, 10)

    required = {
        "MSH-7": message_datetime,
        "MSH-9.1": message_code,
        "MSH-9.2": trigger_event,
        "MSH-10": control_id,
    }
    missing = [name for name, value in required.items() if value is None]
    if missing:
        raise ValueError(f"Missing required MSH fields: {', '.join(missing)}")

    return MessageHeader(
        sending_application=msh_field(msh, 3),
        sending_facility=msh_field(msh, 4),
        message_datetime=message_datetime,
        message_code=message_code,
        trigger_event=trigger_event,
        message_structure=_value_at(message_type, 2),
        control_id=control_id,
        version=msh_field(msh, 12),
    )


def segment_message(raw: str) -> SegmentedMessage:
    segments = split_segments(raw)
    encoding = read_encoding(segments[0])
    grouped = group_segments(segments, encoding.field)
    header = parse_header(grouped["MSH"][0], encoding)
    return SegmentedMessage(encoding, header, grouped)


# Field access

def unescape(value: str, encoding: Encoding) -> str:
    if encoding.escape not in value:
        return value

    replacements = {
        "F": encoding.field,
        "S": encoding.component,
        "T": encoding.subcomponent,
        "R": encoding.repetition,
        "E": encoding.escape,
    }
    escape = re.escape(encoding.escape)
    pattern = re.compile(f"{escape}([FSTRE]){escape}")
    return pattern.sub(lambda match: replacements[match.group(1)], value)


def get_repetitions(segment: list[str] | None, encoding: Encoding, field: int) -> list[str]:
    if segment is None:
        return []
    value = _value_at(segment, field)
    if value is None:
        return []
    return [item for item in value.split(encoding.repetition) if item]


def get_component(value: str | None, encoding: Encoding, component: int) -> str | None:
    if value is None:
        return None
    part = _value_at(value.split(encoding.component), component - 1)
    return unescape(part, encoding) if part is not None else None


def get_field(
    segment: list[str] | None,
    encoding: Encoding,
    field: int,
    component: int | None = None,
) -> str | None:
    repetitions = get_repetitions(segment, encoding, field)
    if not repetitions:
        return None
    if component is None:
        return unescape(repetitions[0], encoding)
    return get_component(repetitions[0], encoding, component)


# Dates and durations

def parse_hl7_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None

    match = DATETIME_PATTERN.fullmatch(value)
    if not match:
        raise ValueError(f"Invalid HL7 datetime: {value!r}")

    year, month, day, hour, minute, second, offset = match.groups()
    tzinfo = None
    if offset:
        sign = 1 if offset[0] == "+" else -1
        tzinfo = timezone(sign * timedelta(hours=int(offset[1:3]), minutes=int(offset[3:5])))

    try:
        return datetime(
            int(year),
            int(month or 1),
            int(day or 1),
            int(hour or 0),
            int(minute or 0),
            int(second or 0),
            tzinfo=tzinfo,
        )
    except ValueError as error:
        raise ValueError(f"Invalid HL7 datetime: {value!r}") from error


def parse_hl7_date(value: str | None) -> date | None:
    parsed = parse_hl7_datetime(value)
    return parsed.date() if parsed else None


def duration_minutes(amount: str | None, unit: str | None) -> int | None:
    if amount is None:
        return None
    try:
        quantity = float(amount)
    except ValueError:
        raise ValueError(f"Invalid duration: {amount!r}") from None

    factor = MINUTES_PER_UNIT.get((unit or "MIN").upper())
    if factor is None:
        raise ValueError(f"Unsupported duration unit: {unit!r}")
    return round(quantity * factor)


# Domain objects

def parse_appointment(message: SegmentedMessage) -> Appointment:
    encoding = message.encoding
    sch = first_segment(message.segments, "SCH")
    if sch is None:
        raise ValueError("Missing SCH segment")

    appointment_id = get_field(sch, encoding, 2, 1) or get_field(sch, encoding, 1, 1)
    if appointment_id is None:
        raise ValueError("Missing appointment ID (SCH-2.1 and SCH-1.1)")

    tq1 = first_segment(message.segments, "TQ1")
    ais = first_segment(message.segments, "AIS")

    start = parse_hl7_datetime(
        get_field(sch, encoding, 11, 4) or get_field(tq1, encoding, 7) or get_field(ais, encoding, 4)
    )
    if start is None:
        raise ValueError("Missing appointment start (SCH-11.4, TQ1-7 and AIS-4)")

    end = parse_hl7_datetime(get_field(sch, encoding, 11, 5) or get_field(tq1, encoding, 8))

    duration = duration_minutes(get_field(sch, encoding, 9), get_field(sch, encoding, 10, 1))
    if duration is None:
        duration = duration_minutes(get_field(ais, encoding, 7), get_field(ais, encoding, 8, 1))
    if duration is None and end is not None:
        duration = int((end - start).total_seconds() // 60)
    if end is None and duration is not None:
        end = start + timedelta(minutes=duration)

    trigger = message.header.trigger_event
    return Appointment(
        appointment_id=appointment_id,
        status=STATUS_BY_TRIGGER[trigger],
        start_datetime=start,
        end_datetime=end,
        duration_minutes=duration,
        filler_status=get_field(sch, encoding, 25, 1),
        reason=get_field(sch, encoding, 7, 2) or get_field(sch, encoding, 7, 1),
        appointment_type=get_field(sch, encoding, 8, 1),
        event_reason=get_field(sch, encoding, 6, 1),
        service=get_field(ais, encoding, 3, 1),
    )


def _select_patient_id(identifiers: list[str], encoding: Encoding) -> tuple[str | None, str | None]:
    candidates = [
        (get_component(identifier, encoding, 1), get_component(identifier, encoding, 5))
        for identifier in identifiers
    ]
    candidates = [candidate for candidate in candidates if candidate[0]]
    for patient_id, id_type in candidates:
        if id_type == PREFERRED_PATIENT_ID_TYPE:
            return patient_id, id_type
    return candidates[0] if candidates else (None, None)


def parse_patient(message: SegmentedMessage) -> Patient | None:
    encoding = message.encoding
    pid = first_segment(message.segments, "PID")
    if pid is None:
        return None

    patient_id, id_type = _select_patient_id(get_repetitions(pid, encoding, 3), encoding)
    return Patient(
        patient_id=patient_id,
        id_type=id_type,
        family_name=get_field(pid, encoding, 5, 1),
        given_name=get_field(pid, encoding, 5, 2),
        birth_date=parse_hl7_date(get_field(pid, encoding, 7)),
        sex=get_field(pid, encoding, 8),
    )


def parse_providers(message: SegmentedMessage) -> list[Provider]:
    encoding = message.encoding
    providers = []
    for aip in message.segments.get("AIP", []):
        provider_id = get_field(aip, encoding, 3, 1)
        if provider_id is None:
            continue
        providers.append(
            Provider(
                provider_id=provider_id,
                family_name=get_field(aip, encoding, 3, 2),
                given_name=get_field(aip, encoding, 3, 3),
                role=get_field(aip, encoding, 4, 1),
            )
        )
    return providers


def parse_location(message: SegmentedMessage) -> Location | None:
    encoding = message.encoding
    ail = first_segment(message.segments, "AIL")
    if ail is None:
        return None
    return Location(
        department=get_field(ail, encoding, 3, 1),
        room=get_field(ail, encoding, 3, 2),
        facility=get_field(ail, encoding, 3, 4),
    )


def parse_notes(message: SegmentedMessage) -> list[str]:
    encoding = message.encoding
    notes = [get_field(nte, encoding, 3) for nte in message.segments.get("NTE", [])]
    return [note for note in notes if note]


def parse_message(raw: str) -> AppointmentMessage:
    message = segment_message(raw)
    header = message.header

    if header.message_code != "SIU":
        raise ValueError(f"Unsupported message type: {header.message_code}")
    if header.trigger_event not in STATUS_BY_TRIGGER:
        raise ValueError(f"Unsupported trigger event: {header.trigger_event}")

    return AppointmentMessage(
        message_id=header.control_id,
        message_type=f"{header.message_code}^{header.trigger_event}",
        trigger_event=header.trigger_event,
        event_type=EVENT_TYPE_BY_TRIGGER[header.trigger_event],
        message_datetime=parse_hl7_datetime(header.message_datetime),
        sending_facility=header.sending_facility,
        appointment=parse_appointment(message),
        patient=parse_patient(message),
        location=parse_location(message),
        providers=parse_providers(message),
        notes=parse_notes(message),
    )
