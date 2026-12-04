from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True)
class Encoding:
    field: str
    component: str
    repetition: str
    escape: str
    subcomponent: str


@dataclass(frozen=True)
class MessageHeader:
    sending_application: str | None
    sending_facility: str | None
    message_datetime: str
    message_code: str
    trigger_event: str
    message_structure: str | None
    control_id: str
    version: str | None


@dataclass(frozen=True)
class SegmentedMessage:
    encoding: Encoding
    header: MessageHeader
    segments: dict[str, list[list[str]]]


@dataclass(frozen=True)
class Appointment:
    appointment_id: str
    status: str
    start_datetime: datetime
    end_datetime: datetime | None
    duration_minutes: int | None
    filler_status: str | None
    reason: str | None
    appointment_type: str | None
    event_reason: str | None
    service: str | None


@dataclass(frozen=True)
class Patient:
    patient_id: str | None
    id_type: str | None
    family_name: str | None
    given_name: str | None
    birth_date: date | None
    sex: str | None


@dataclass(frozen=True)
class Provider:
    provider_id: str
    family_name: str | None
    given_name: str | None
    role: str | None


@dataclass(frozen=True)
class Location:
    department: str | None
    room: str | None
    facility: str | None


@dataclass(frozen=True)
class AppointmentMessage:
    message_id: str
    message_type: str
    trigger_event: str
    event_type: str
    message_datetime: datetime
    sending_facility: str | None
    appointment: Appointment
    patient: Patient | None
    location: Location | None
    providers: list[Provider] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return _to_json_value(asdict(self))


def _to_json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _to_json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_json_value(item) for item in value]
    return value
