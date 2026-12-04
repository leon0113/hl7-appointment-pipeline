from pipeline.hl7_parser import parse_message


def test_missing_pid_gives_null_patient(s12_raw, remove_segment):
    result = parse_message(remove_segment(s12_raw, "PID"))

    assert result.patient is None
    assert result.appointment.appointment_id == "APT3001"


def test_missing_aip_gives_empty_providers(s12_raw, remove_segment):
    assert parse_message(remove_segment(s12_raw, "AIP")).providers == []


def test_missing_ail_gives_null_location(s12_raw, remove_segment):
    assert parse_message(remove_segment(s12_raw, "AIL")).location is None


def test_missing_nte_gives_empty_notes(s12_raw):
    assert parse_message(s12_raw).notes == []


def test_missing_birth_date(s12_raw):
    raw = s12_raw.replace("||19920705|M", "|||M")
    patient = parse_message(raw).patient

    assert patient.birth_date is None
    assert patient.sex == "M"


def test_missing_patient_name(s12_raw):
    raw = s12_raw.replace("||Islam^Rafiq||", "||||")
    patient = parse_message(raw).patient

    assert patient.family_name is None
    assert patient.given_name is None
    assert patient.patient_id == "P30011"


def test_missing_duration_is_computed_from_end(s12_raw, remove_segment):
    raw = remove_segment(s12_raw, "AIS").replace("|30|MIN|", "|||")
    assert parse_message(raw).appointment.duration_minutes == 30


def test_missing_end_is_computed_from_duration(s12_raw):
    raw = s12_raw.replace("^20260415113000+0600", "")
    appointment = parse_message(raw).appointment

    assert appointment.end_datetime.isoformat() == "2026-04-15T11:30:00+06:00"


def test_missing_sch_id_falls_back_to_placer_id(s12_raw):
    raw = s12_raw.replace("SCH|APT3001^EPIC|APT3001^EPIC|", "SCH|APT3001^EPIC||")
    assert parse_message(raw).appointment.appointment_id == "APT3001"
