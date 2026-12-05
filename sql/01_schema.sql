CREATE TABLE IF NOT EXISTS dim_department (
    department       TEXT PRIMARY KEY,
    department_name  TEXT NOT NULL,
    avg_visit_value  NUMERIC(10, 2) NOT NULL
);

INSERT INTO dim_department (department, department_name, avg_visit_value) VALUES
    ('CARDIO', 'Cardiology', 180.00),
    ('DERM', 'Dermatology', 120.00),
    ('ORTHO', 'Orthopedics', 160.00),
    ('PEDS', 'Pediatrics', 90.00),
    ('GENMED', 'General Medicine', 75.00)
ON CONFLICT (department) DO NOTHING;

CREATE TABLE IF NOT EXISTS dim_patient (
    patient_id   TEXT PRIMARY KEY,
    family_name  TEXT,
    given_name   TEXT,
    birth_date   DATE,
    sex          TEXT,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dim_provider (
    provider_id  TEXT PRIMARY KEY,
    family_name  TEXT,
    given_name   TEXT,
    department   TEXT,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fact_appointments (
    appointment_id         TEXT PRIMARY KEY,
    patient_id             TEXT REFERENCES dim_patient (patient_id),
    provider_id            TEXT REFERENCES dim_provider (provider_id),
    department             TEXT REFERENCES dim_department (department),
    room                   TEXT,
    status                 TEXT NOT NULL,
    start_datetime         TIMESTAMPTZ NOT NULL,
    end_datetime           TIMESTAMPTZ,
    duration_minutes       INT,
    reason                 TEXT,
    appointment_type       TEXT,
    service                TEXT,
    last_trigger_event     TEXT NOT NULL,
    last_message_id        TEXT NOT NULL,
    last_message_datetime  TIMESTAMPTZ NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fact_appointment_events (
    message_id        TEXT PRIMARY KEY,
    appointment_id    TEXT NOT NULL,
    trigger_event     TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    message_datetime  TIMESTAMPTZ NOT NULL,
    start_datetime    TIMESTAMPTZ NOT NULL,
    duration_minutes  INT,
    event_reason      TEXT,
    source            TEXT,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rejected_messages (
    source       TEXT PRIMARY KEY,
    error        TEXT NOT NULL,
    raw_message  TEXT NOT NULL,
    received_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_appt_start ON fact_appointments (start_datetime);
CREATE INDEX IF NOT EXISTS idx_fact_appt_status ON fact_appointments (status);
CREATE INDEX IF NOT EXISTS idx_fact_appt_provider ON fact_appointments (provider_id);
CREATE INDEX IF NOT EXISTS idx_events_appointment ON fact_appointment_events (appointment_id, message_datetime);
