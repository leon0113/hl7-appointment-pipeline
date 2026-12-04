import json
from datetime import date, datetime, timedelta, timezone

import pytest

from pipeline.hl7_parser import parse_hl7_datetime, parse_message

DHAKA = timezone(timedelta(hours=6))


def test_parse_s12_booking(s12_raw):
    result = parse_message(s12_raw)

    assert result.message_id == "MSG00101"
    assert result.message_type == "SIU^S12"
    assert result.event_type == "BOOKED"
    assert result.message_datetime == datetime(2026, 4, 5, 10, 30, tzinfo=DHAKA)

    appointment = result.appointment
    assert appointment.appointment_id == "APT3001"
    assert appointment.status == "SCHEDULED"
    assert appointment.start_datetime == datetime(2026, 4, 15, 11, 0, tzinfo=DHAKA)
    assert appointment.end_datetime == datetime(2026, 4, 15, 11, 30, tzinfo=DHAKA)
    assert appointment.duration_minutes == 30
    assert appointment.reason == "Skin consultation"
    assert appointment.service == "DERMCON"


def test_parse_patient_location_and_provider(s12_raw):
    result = parse_message(s12_raw)

    assert result.patient.patient_id == "P30011"
    assert result.patient.id_type == "MR"
    assert result.patient.family_name == "Islam"
    assert result.patient.given_name == "Rafiq"
    assert result.patient.birth_date == date(1992, 7, 5)
    assert result.patient.sex == "M"

    assert result.location.department == "DERM"
    assert result.location.room == "112"
    assert result.location.facility == "CITYCLINIC"

    assert len(result.providers) == 1
    assert result.providers[0].provider_id == "DR031"
    assert result.providers[0].role == "ATTENDING"


@pytest.mark.parametrize(
    ("fixture_name", "event_type", "status", "duration"),
    [
        ("s12_raw", "BOOKED", "SCHEDULED", 30),
        ("s14_raw", "MODIFIED", "SCHEDULED", 45),
        ("s15_raw", "CANCELLED", "CANCELLED", 45),
    ],
)
def test_lifecycle_events(request, fixture_name, event_type, status, duration):
    result = parse_message(request.getfixturevalue(fixture_name))

    assert result.event_type == event_type
    assert result.appointment.status == status
    assert result.appointment.duration_minutes == duration


@pytest.mark.parametrize(
    ("trigger", "event_type", "status"),
    [
        ("S13", "RESCHEDULED", "SCHEDULED"),
        ("S17", "DELETED", "DELETED"),
        ("S26", "NO_SHOW", "NO_SHOW"),
    ],
)
def test_other_trigger_events(s12_raw, trigger, event_type, status):
    result = parse_message(s12_raw.replace("SIU^S12", f"SIU^{trigger}"))

    assert result.event_type == event_type
    assert result.appointment.status == status


def test_cancel_reason_and_note(s14_raw, s15_raw):
    assert parse_message(s15_raw).appointment.event_reason == "PATREQ"
    assert parse_message(s14_raw).notes == ["Extended to 45 minutes for skin biopsy"]


@pytest.mark.parametrize("line_ending", ["\n", "\r", "\r\n"])
def test_line_endings_give_same_result(s12_raw, line_ending):
    raw = s12_raw.replace("\n", line_ending)
    assert parse_message(raw) == parse_message(s12_raw)


def test_custom_separators():
    raw = (
        "MSH#*~\\&#EPIC#CITYCLINIC#PIPELINE#HUB#20260405103000+0600##SIU*S12*SIU_S12#MSG00999#P#2.5.1\n"
        "SCH#APT9001*EPIC#APT9001*EPIC#####ROUTINE#FOLLOWUP#20#MIN#**20*20260410090000+0600"
    )
    result = parse_message(raw)

    assert result.message_id == "MSG00999"
    assert result.appointment.appointment_id == "APT9001"
    assert result.appointment.duration_minutes == 20


def test_escape_sequence_is_decoded(s14_raw):
    raw = s14_raw.replace("for skin biopsy", "biopsy \\T\\ dressing")
    assert parse_message(raw).notes == ["Extended to 45 minutes biopsy & dressing"]


def test_mr_identifier_is_preferred(s12_raw):
    raw = s12_raw.replace("P30011^^^CITYCLINIC^MR", "1987654321^^^NID^NI~P30011^^^CITYCLINIC^MR")
    assert parse_message(raw).patient.patient_id == "P30011"


def test_first_identifier_used_when_no_mr(s12_raw):
    raw = s12_raw.replace("P30011^^^CITYCLINIC^MR", "1987654321^^^NID^NI")
    patient = parse_message(raw).patient

    assert patient.patient_id == "1987654321"
    assert patient.id_type == "NI"


def test_repeating_providers_are_kept(s12_raw):
    raw = s12_raw.rstrip("\n") + "\nAIP|2||DR014^Akter^Nusrat|CONSULTING\n"
    providers = parse_message(raw).providers

    assert [provider.provider_id for provider in providers] == ["DR031", "DR014"]


def test_start_falls_back_to_ais(s12_raw):
    raw = s12_raw.replace("^^30^20260415110000+0600^20260415113000+0600", "")
    appointment = parse_message(raw).appointment

    assert appointment.start_datetime == datetime(2026, 4, 15, 11, 0, tzinfo=DHAKA)
    assert appointment.end_datetime == datetime(2026, 4, 15, 11, 30, tzinfo=DHAKA)


def test_to_dict_is_json_serializable(s14_raw):
    payload = parse_message(s14_raw).to_dict()
    text = json.dumps(payload)

    assert payload["appointment"]["start_datetime"] == "2026-04-15T11:00:00+06:00"
    assert payload["patient"]["birth_date"] == "1992-07-05"
    assert "APT3001" in text


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026", "2026-01-01T00:00:00"),
        ("20260415", "2026-04-15T00:00:00"),
        ("202604151100", "2026-04-15T11:00:00"),
        ("20260415110000", "2026-04-15T11:00:00"),
        ("20260415110000+0600", "2026-04-15T11:00:00+06:00"),
        ("20260415110000.1234-0500", "2026-04-15T11:00:00-05:00"),
    ],
)
def test_datetime_precision(value, expected):
    assert parse_hl7_datetime(value).isoformat() == expected
