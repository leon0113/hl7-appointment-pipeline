import re
from pipeline.models import Encoding, MessageHeader, SegmentedMessage


SEGMENT_ID_PATTERN = re.compile(r"[A-Z][A-Z0-9]{2}")


def split_segments(raw: str) -> list[str]:
    if not raw or not raw.split():
        raise ValueError("raw must be a non-empty string")
    
    normalized = raw.lstrip("").replace("\r\n", "\r").replace("\n", "\r")
    return [segment.strip() for segment in normalized.split("\r") if segment.strip()]




def group_segments(segments: list[str], field_separator: str = "|") -> dict[str, list[list[str]]]:
    if not segments[0].startswith("MSH"):
        raise ValueError("message must start with MSH segment")
    
    grouped: dict[str, list[list[str]]] = {}
    
    for segment in segments:
        fields = segment.split(field_separator)
        segment_id = fields[0]
        
        if not SEGMENT_ID_PATTERN.fullmatch(segment_id):
            raise ValueError(f"invalid segment id: {segment_id}")
        
        grouped.setdefault(segment_id, []).append(fields)
    
    return grouped



def first_segment(grouped: dict[str, list[list[str]]], segment_id: str) -> list[str] | None:
    seg = grouped.get(segment_id)
    
    return seg[0] if seg else None



def read_encoding(first_segment: str) -> Encoding:
    if not first_segment.startswith("MSH"):
        raise ValueError("Message must start with an MSH segment")
    if len(first_segment) < 8:
        raise ValueError("MSH segment is too short to contain encoding characters")

    field = first_segment[3]
    encoding_chars = first_segment[4:].split(field, 1)[0]
    if len(encoding_chars) < 4:
        raise ValueError(f"Invalid encoding characters: {encoding_chars!r}")

    component, repetition, escape, subcomponent = encoding_chars[:4]
    if len({field, component, repetition, escape, subcomponent}) < 5:
        raise ValueError(f"Encoding characters must be distinct: {field + encoding_chars!r}")

    return Encoding(field, component, repetition, escape, subcomponent)



def _value_at(values: list[str], index: int) -> str | None:
    if index < len(values) and values[index]:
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
