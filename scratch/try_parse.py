import json
from pathlib import Path

from pipeline.hl7_parser import parse_hl7_datetime, parse_message

for path in sorted(Path("sample_messages").glob("*.hl7")):
    result = parse_message(path.read_text(encoding="utf-8"))
    appointment = result.appointment
    print(
        path.name,
        result.event_type,
        appointment.appointment_id,
        appointment.status,
        appointment.duration_minutes,
        appointment.end_datetime.isoformat(),
    )

raw = Path("sample_messages/02_s14_modify.hl7").read_text(encoding="utf-8")
print(json.dumps(parse_message(raw).to_dict(), indent=2))

for value in ["2026", "202604", "20260415", "202604151100", "20260415110000", "20260415110000.1234-0500"]:
    print(value, "->", parse_hl7_datetime(value).isoformat())

base = raw.replace("\n", "\r")
print("CR only:", parse_message(base).appointment.appointment_id)

without_pid = "\n".join(line for line in raw.splitlines() if not line.startswith("PID"))
print("Missing PID:", parse_message(without_pid).patient)

escaped = raw.replace("for skin biopsy", "biopsy \\T\\ dressing")
print("Escaped note:", parse_message(escaped).notes)

two_ids = raw.replace("P30011^^^CITYCLINIC^MR", "1987654321^^^NID^NI~P30011^^^CITYCLINIC^MR")
print("MR preferred:", parse_message(two_ids).patient.patient_id)

bad_messages = {
    "unsupported trigger": raw.replace("SIU^S14", "SIU^S99"),
    "not SIU": raw.replace("SIU^S14", "ADT^A01"),
    "missing SCH": "\n".join(line for line in raw.splitlines() if not line.startswith("SCH")),
    "bad datetime": raw.replace("20260408160000+0600", "2026-04-08"),
}
for label, bad in bad_messages.items():
    try:
        parse_message(bad)
    except ValueError as error:
        print(f"{label}: {error}")
