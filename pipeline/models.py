from dataclasses import dataclass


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
