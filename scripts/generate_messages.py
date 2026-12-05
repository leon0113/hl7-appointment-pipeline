import argparse
import random
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

DHAKA = timezone(timedelta(hours=6))
PERIOD_START = datetime(2025, 12, 1, tzinfo=DHAKA)
PERIOD_DAYS = 365
GENERATED_AT = datetime(2026, 12, 1, tzinfo=DHAKA)

DEPARTMENTS = {
    "CARDIO": {"service": ("CARDCON", "Cardiology consult"), "durations": [30, 45, 60]},
    "DERM": {"service": ("DERMCON", "Dermatology consult"), "durations": [15, 30]},
    "ORTHO": {"service": ("ORTHCON", "Orthopedic consult"), "durations": [30, 45]},
    "PEDS": {"service": ("PEDCON", "Pediatric visit"), "durations": [15, 30]},
    "GENMED": {"service": ("GENCON", "General consult"), "durations": [15, 20, 30]},
}

PROVIDERS = [
    ("DR001", "Hossain", "Kamal", "CARDIO"),
    ("DR002", "Rahman", "Nadia", "CARDIO"),
    ("DR011", "Ahmed", "Sabina", "DERM"),
    ("DR012", "Karim", "Faisal", "DERM"),
    ("DR021", "Chowdhury", "Farhana", "ORTHO"),
    ("DR022", "Islam", "Tariq", "ORTHO"),
    ("DR031", "Akter", "Nusrat", "PEDS"),
    ("DR032", "Siddique", "Imran", "PEDS"),
    ("DR041", "Begum", "Ruma", "GENMED"),
    ("DR042", "Uddin", "Jamal", "GENMED"),
    ("DR043", "Sarkar", "Lina", "GENMED"),
    ("DR044", "Haque", "Rezaul", "GENMED"),
]

FAMILY_NAMES = ["Rahman", "Hossain", "Islam", "Ahmed", "Khan", "Akter", "Chowdhury", "Uddin", "Begum", "Sarkar"]
GIVEN_NAMES = ["Rafiq", "Ayesha", "Tanvir", "Nusrat", "Imran", "Farzana", "Sakib", "Mitu", "Arif", "Shirin"]
REASONS = [("ROUTINE", "Routine visit"), ("FOLLOWUP", "Follow-up visit"), ("NEW", "New problem")]
CANCEL_REASONS = [("PATREQ", "Patient request"), ("PROVUNAV", "Provider unavailable"), ("WEATHER", "Weather")]

PATIENT_COUNT = 400
APPOINTMENT_COUNT = 650

MODIFY_RATE = 0.15
RESCHEDULE_RATE = 0.12
CANCEL_RATE = 0.18
NO_SHOW_RATE = 0.09
DELETE_RATE = 0.01

LATE_ARRIVAL_RATE = 0.03
DUPLICATE_RATE = 0.01
MISSING_PID_RATE = 0.02
MISSING_DOB_RATE = 0.04
MISSING_NAME_RATE = 0.02
MALFORMED_RATE = 0.05


@dataclass
class Patient:
    patient_id: str
    family_name: str
    given_name: str
    birth_date: str
    sex: str


@dataclass
class Event:
    trigger: str
    sent_at: datetime
    start: datetime
    duration: int
    cancel_reason: tuple[str, str] | None = None


@dataclass
class AppointmentPlan:
    appointment_id: str
    patient: Patient
    provider: tuple[str, str, str, str]
    reason: tuple[str, str]
    room: str
    events: list[Event] = field(default_factory=list)


def hl7_time(value: datetime) -> str:
    return value.strftime("%Y%m%d%H%M%S%z")


def make_patients(rng: random.Random) -> list[Patient]:
    patients = []
    for number in range(1, PATIENT_COUNT + 1):
        birth = datetime(1950, 1, 1) + timedelta(days=rng.randint(0, 365 * 70))
        patients.append(
            Patient(
                patient_id=f"P{number:05d}",
                family_name=rng.choice(FAMILY_NAMES),
                given_name=rng.choice(GIVEN_NAMES),
                birth_date=birth.strftime("%Y%m%d"),
                sex=rng.choice(["M", "F"]),
            )
        )
    return patients


def random_slot(rng: random.Random) -> datetime:
    while True:
        day = PERIOD_START + timedelta(days=rng.randint(0, PERIOD_DAYS - 1))
        if day.weekday() < 5:
            break
    minutes = rng.randrange(9 * 60, 17 * 60, 15)
    return day.replace(hour=minutes // 60, minute=minutes % 60)


def plan_appointment(rng: random.Random, number: int, patients: list[Patient]) -> AppointmentPlan:
    provider = rng.choice(PROVIDERS)
    department = provider[3]
    plan = AppointmentPlan(
        appointment_id=f"APT{number:05d}",
        patient=rng.choice(patients),
        provider=provider,
        reason=rng.choice(REASONS),
        room=str(100 + rng.randint(1, 20)),
    )

    start = random_slot(rng)
    duration = rng.choice(DEPARTMENTS[department]["durations"])
    booked_at = start - timedelta(days=rng.randint(1, 30), hours=rng.randint(1, 8))
    plan.events.append(Event("S12", booked_at, start, duration))
    last_sent = booked_at

    if rng.random() < MODIFY_RATE:
        sent = last_sent + (start - last_sent) * rng.uniform(0.2, 0.6)
        duration = rng.choice(DEPARTMENTS[department]["durations"])
        plan.events.append(Event("S14", sent, start, duration))
        last_sent = sent

    if rng.random() < RESCHEDULE_RATE:
        sent = last_sent + (start - last_sent) * rng.uniform(0.3, 0.8)
        start = start + timedelta(days=rng.randint(1, 14))
        if start.weekday() >= 5:
            start += timedelta(days=7 - start.weekday())
        plan.events.append(Event("S13", sent, start, duration))
        last_sent = sent

    outcome = rng.random()
    if outcome < CANCEL_RATE:
        lead = timedelta(hours=rng.choice([2, 6, 12, 24, 48, 72, 120, 240]))
        sent = max(start - lead, last_sent + timedelta(minutes=30))
        plan.events.append(Event("S15", sent, start, duration, rng.choice(CANCEL_REASONS)))
    elif outcome < CANCEL_RATE + NO_SHOW_RATE:
        sent = start + timedelta(minutes=duration + rng.randint(15, 120))
        if sent < GENERATED_AT:
            plan.events.append(Event("S26", sent, start, duration))
    elif outcome < CANCEL_RATE + NO_SHOW_RATE + DELETE_RATE:
        plan.events.append(Event("S17", last_sent + timedelta(hours=1), start, duration))

    return plan


def build_message(rng: random.Random, plan: AppointmentPlan, event: Event, control_id: str) -> str:
    provider_id, provider_family, provider_given, department = plan.provider
    service_code, service_text = DEPARTMENTS[department]["service"]
    end = event.start + timedelta(minutes=event.duration)
    filler_status = {"S15": "Cancelled", "S17": "Deleted", "S26": "Noshow"}.get(event.trigger, "Booked")
    event_reason = "^".join(event.cancel_reason) if event.cancel_reason else ""
    timing = f"^^{event.duration}^{hl7_time(event.start)}^{hl7_time(end)}"

    segments = [
        f"MSH|^~\\&|EPIC|CITYCLINIC|PIPELINE|HUB|{hl7_time(event.sent_at)}||SIU^{event.trigger}^SIU_S12|{control_id}|P|2.5.1",
        f"SCH|{plan.appointment_id}^EPIC|{plan.appointment_id}^EPIC||||{event_reason}|{'^'.join(plan.reason)}|"
        f"{plan.reason[0]}|{event.duration}|MIN|{timing}" + "|" * 14 + filler_status,
    ]

    patient = plan.patient
    if rng.random() >= MISSING_PID_RATE:
        name = "" if rng.random() < MISSING_NAME_RATE else f"{patient.family_name}^{patient.given_name}"
        birth_date = "" if rng.random() < MISSING_DOB_RATE else patient.birth_date
        segments.append(f"PID|1||{patient.patient_id}^^^CITYCLINIC^MR||{name}||{birth_date}|{patient.sex}")

    segments += [
        "RGS|1",
        f"AIS|1||{service_code}^{service_text}|{hl7_time(event.start)}|||{event.duration}|MIN",
        f"AIL|1||{department}^{plan.room}^^CITYCLINIC",
        f"AIP|1||{provider_id}^{provider_family}^{provider_given}|ATTENDING",
    ]
    return "\n".join(segments) + "\n"


def corrupt(rng: random.Random, raw: str) -> str:
    lines = raw.splitlines()
    kind = rng.choice(["truncated", "no_sch", "bad_datetime", "bad_trigger", "no_control_id", "garbage"])
    if kind == "truncated":
        return lines[0][: rng.randint(4, 7)] + "\n"
    if kind == "no_sch":
        return "\n".join(line for line in lines if not line.startswith("SCH")) + "\n"
    if kind == "bad_datetime":
        msh = lines[0].split("|")
        msh[6] = "2026-13-45 10:00"
        return "\n".join(["|".join(msh)] + lines[1:]) + "\n"
    if kind == "bad_trigger":
        return raw.replace("SIU^S", "SIU^X", 1)
    if kind == "no_control_id":
        msh = lines[0].split("|")
        msh[9] = ""
        return "\n".join(["|".join(msh)] + lines[1:]) + "\n"
    return "THIS IS NOT AN HL7 MESSAGE\n"


def generate(output_dir: Path, seed: int) -> dict[str, int]:
    rng = random.Random(seed)
    patients = make_patients(rng)
    plans = [plan_appointment(rng, number, patients) for number in range(1, APPOINTMENT_COUNT + 1)]

    deliveries = []
    message_number = 0
    for plan in plans:
        for event in plan.events:
            message_number += 1
            control_id = f"MSG{message_number:06d}"
            raw = build_message(rng, plan, event, control_id)
            arrival = event.sent_at
            if rng.random() < LATE_ARRIVAL_RATE:
                arrival += timedelta(days=rng.randint(1, 5))
            deliveries.append((arrival, control_id, raw))
            if rng.random() < DUPLICATE_RATE:
                deliveries.append((arrival + timedelta(minutes=5), control_id, raw))

    deliveries.sort(key=lambda delivery: delivery[0])

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    malformed = 0
    for position, (_, control_id, raw) in enumerate(deliveries, start=1):
        if rng.random() < MALFORMED_RATE:
            raw = corrupt(rng, raw)
            malformed += 1
        path = output_dir / f"{position:05d}_{control_id}.hl7"
        path.write_text(raw, encoding="utf-8")

    return {
        "appointments": len(plans),
        "events": message_number,
        "files": len(deliveries),
        "duplicates": len(deliveries) - message_number,
        "malformed": malformed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic HL7 SIU messages.")
    parser.add_argument("--output", type=Path, default=Path("data/generated"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    summary = generate(args.output, args.seed)
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
