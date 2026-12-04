import pytest

from pipeline.hl7_parser import parse_message


def _drop(raw: str, segment_id: str) -> str:
    return "\n".join(line for line in raw.splitlines() if not line.startswith(segment_id))


MALFORMED_CASES = [
    ("empty", lambda raw: "", "Empty message"),
    ("whitespace only", lambda raw: "  \n \r\n", "Empty message"),
    ("does not start with MSH", lambda raw: _drop(raw, "MSH"), "must start with an MSH segment"),
    ("truncated MSH", lambda raw: "MSH|^~", "too short"),
    ("duplicate encoding characters", lambda raw: raw.replace("^~\\&", "^^\\&", 1), "must be distinct"),
    ("invalid segment ID", lambda raw: raw.replace("PID|", "pid|"), "Invalid segment ID"),
    ("missing control ID", lambda raw: raw.replace("|MSG00101|", "||"), "MSH-10"),
    ("missing trigger event", lambda raw: raw.replace("SIU^S12^SIU_S12", "SIU"), "MSH-9.2"),
    ("missing message datetime", lambda raw: raw.replace("|20260405103000+0600|", "||"), "MSH-7"),
    ("not an SIU message", lambda raw: raw.replace("SIU^S12", "ADT^A01"), "Unsupported message type"),
    ("unsupported trigger", lambda raw: raw.replace("SIU^S12", "SIU^S99"), "Unsupported trigger event"),
    ("missing SCH", lambda raw: _drop(raw, "SCH"), "Missing SCH segment"),
    (
        "missing appointment ID",
        lambda raw: raw.replace("SCH|APT3001^EPIC|APT3001^EPIC|", "SCH|||"),
        "Missing appointment ID",
    ),
    (
        "missing start time",
        lambda raw: raw.replace("^^30^20260415110000+0600^20260415113000+0600", "").replace(
            "Dermatology consult|20260415110000+0600|", "Dermatology consult||"
        ),
        "Missing appointment start",
    ),
    ("invalid datetime", lambda raw: raw.replace("20260405103000+0600", "2026-04-05"), "Invalid HL7 datetime"),
    ("impossible date", lambda raw: raw.replace("19920705", "19921345"), "Invalid HL7 datetime"),
    ("non-numeric duration", lambda raw: raw.replace("|30|MIN|", "|thirty|MIN|"), "Invalid duration"),
    ("unknown duration unit", lambda raw: raw.replace("|30|MIN|", "|30|WEEKS|"), "Unsupported duration unit"),
]


@pytest.mark.parametrize(
    ("transform", "message"),
    [(transform, message) for _, transform, message in MALFORMED_CASES],
    ids=[case_id for case_id, _, _ in MALFORMED_CASES],
)
def test_malformed_message_is_rejected(s12_raw, transform, message):
    with pytest.raises(ValueError, match=message):
        parse_message(transform(s12_raw))
