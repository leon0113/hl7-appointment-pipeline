import re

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