CREATE OR REPLACE VIEW v_reporting_period AS
SELECT TIMESTAMPTZ '2026-12-01 00:00:00+06' AS as_of;

CREATE OR REPLACE VIEW v_appointments AS
SELECT
    fa.appointment_id,
    fa.patient_id,
    fa.provider_id,
    CONCAT_WS(' ', p.given_name, p.family_name) AS provider_name,
    fa.department,
    d.department_name,
    d.avg_visit_value,
    fa.status,
    fa.start_datetime,
    fa.duration_minutes,
    fa.start_datetime < rp.as_of AS is_past,
    CASE
        WHEN fa.status IN ('CANCELLED', 'NO_SHOW', 'DELETED') THEN fa.status
        WHEN fa.start_datetime < rp.as_of THEN 'ATTENDED'
        ELSE 'UPCOMING'
    END AS outcome
FROM fact_appointments fa
CROSS JOIN v_reporting_period rp
LEFT JOIN dim_provider p ON p.provider_id = fa.provider_id
LEFT JOIN dim_department d ON d.department = fa.department;

CREATE OR REPLACE VIEW v_cancellations AS
SELECT DISTINCT ON (e.appointment_id)
    e.appointment_id,
    e.message_datetime AS cancelled_at,
    e.start_datetime,
    e.event_reason,
    ROUND(EXTRACT(EPOCH FROM (e.start_datetime - e.message_datetime)) / 3600.0, 1) AS lead_hours
FROM fact_appointment_events e
JOIN fact_appointments fa ON fa.appointment_id = e.appointment_id
WHERE e.trigger_event = 'S15' AND fa.status = 'CANCELLED'
ORDER BY e.appointment_id, e.message_datetime DESC;

CREATE OR REPLACE VIEW v_kpi_summary AS
WITH base AS (
    SELECT * FROM v_appointments WHERE outcome <> 'DELETED'
),
counts AS (
    SELECT
        COUNT(*) AS total_appointments,
        COUNT(*) FILTER (WHERE outcome = 'ATTENDED') AS attended,
        COUNT(*) FILTER (WHERE outcome = 'NO_SHOW') AS no_shows,
        COUNT(*) FILTER (WHERE outcome = 'CANCELLED') AS cancelled,
        COUNT(*) FILTER (WHERE outcome = 'UPCOMING') AS upcoming,
        SUM(avg_visit_value) FILTER (WHERE outcome = 'NO_SHOW') AS no_show_lost_revenue,
        SUM(avg_visit_value) FILTER (WHERE outcome = 'CANCELLED') AS cancelled_revenue_at_risk
    FROM base
),
rescheduled AS (
    SELECT COUNT(DISTINCT appointment_id) AS rescheduled
    FROM fact_appointment_events
    WHERE trigger_event = 'S13'
),
lead AS (
    SELECT
        ROUND(AVG(lead_hours), 1) AS avg_cancel_lead_hours,
        COUNT(*) FILTER (WHERE lead_hours < 24) AS late_cancellations
    FROM v_cancellations
)
SELECT
    c.total_appointments,
    c.attended,
    c.no_shows,
    c.cancelled,
    c.upcoming,
    ROUND(100.0 * c.no_shows / NULLIF(c.attended + c.no_shows, 0), 1) AS no_show_rate_pct,
    ROUND(100.0 * c.cancelled / NULLIF(c.total_appointments, 0), 1) AS cancellation_rate_pct,
    ROUND(100.0 * r.rescheduled / NULLIF(c.total_appointments, 0), 1) AS reschedule_rate_pct,
    l.avg_cancel_lead_hours,
    l.late_cancellations,
    c.no_show_lost_revenue,
    c.cancelled_revenue_at_risk
FROM counts c
CROSS JOIN rescheduled r
CROSS JOIN lead l;

CREATE OR REPLACE VIEW v_monthly_trend AS
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', start_datetime AT TIME ZONE 'Asia/Dhaka')::date AS month,
        COUNT(*) AS appointments,
        COUNT(*) FILTER (WHERE outcome = 'ATTENDED') AS attended,
        COUNT(*) FILTER (WHERE outcome = 'NO_SHOW') AS no_shows,
        COUNT(*) FILTER (WHERE outcome = 'CANCELLED') AS cancelled
    FROM v_appointments
    WHERE outcome <> 'DELETED' AND is_past
    GROUP BY 1
)
SELECT
    month,
    appointments,
    attended,
    no_shows,
    cancelled,
    ROUND(100.0 * no_shows / NULLIF(attended + no_shows, 0), 1) AS no_show_rate_pct,
    LAG(appointments) OVER (ORDER BY month) AS prev_month_appointments,
    ROUND(
        100.0 * (appointments - LAG(appointments) OVER (ORDER BY month))
        / NULLIF(LAG(appointments) OVER (ORDER BY month), 0),
        1
    ) AS mom_change_pct
FROM monthly
ORDER BY month;

CREATE OR REPLACE VIEW v_department_metrics AS
SELECT
    department,
    department_name,
    COUNT(*) AS appointments,
    COUNT(*) FILTER (WHERE outcome = 'NO_SHOW') AS no_shows,
    COUNT(*) FILTER (WHERE outcome = 'CANCELLED') AS cancelled,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'NO_SHOW')
        / NULLIF(COUNT(*) FILTER (WHERE outcome IN ('ATTENDED', 'NO_SHOW')), 0),
        1
    ) AS no_show_rate_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'CANCELLED') / NULLIF(COUNT(*), 0), 1) AS cancellation_rate_pct,
    COALESCE(SUM(avg_visit_value) FILTER (WHERE outcome = 'NO_SHOW'), 0) AS no_show_lost_revenue
FROM v_appointments
WHERE outcome <> 'DELETED'
GROUP BY department, department_name
ORDER BY no_show_lost_revenue DESC;

CREATE OR REPLACE VIEW v_provider_utilization AS
SELECT
    provider_id,
    provider_name,
    department,
    COUNT(*) FILTER (WHERE outcome IN ('ATTENDED', 'NO_SHOW')) AS past_appointments,
    COALESCE(SUM(duration_minutes) FILTER (WHERE outcome IN ('ATTENDED', 'NO_SHOW')), 0) AS booked_minutes,
    COALESCE(SUM(duration_minutes) FILTER (WHERE outcome = 'ATTENDED'), 0) AS attended_minutes,
    ROUND(
        100.0 * SUM(duration_minutes) FILTER (WHERE outcome = 'ATTENDED')
        / NULLIF(SUM(duration_minutes) FILTER (WHERE outcome IN ('ATTENDED', 'NO_SHOW')), 0),
        1
    ) AS booked_time_utilization_pct
FROM v_appointments
WHERE outcome <> 'DELETED'
GROUP BY provider_id, provider_name, department
ORDER BY booked_time_utilization_pct;

CREATE OR REPLACE VIEW v_cancellation_lead_time AS
SELECT
    CASE
        WHEN lead_hours < 24 THEN '1. under 24h'
        WHEN lead_hours < 72 THEN '2. 1-3 days'
        WHEN lead_hours < 168 THEN '3. 3-7 days'
        ELSE '4. over 7 days'
    END AS lead_bucket,
    COUNT(*) AS cancellations,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM v_cancellations
GROUP BY 1
ORDER BY 1;

CREATE OR REPLACE VIEW v_no_show_by_weekday AS
SELECT
    EXTRACT(ISODOW FROM start_datetime AT TIME ZONE 'Asia/Dhaka')::int AS weekday_number,
    TO_CHAR(start_datetime AT TIME ZONE 'Asia/Dhaka', 'Dy') AS weekday,
    COUNT(*) FILTER (WHERE outcome IN ('ATTENDED', 'NO_SHOW')) AS past_appointments,
    COUNT(*) FILTER (WHERE outcome = 'NO_SHOW') AS no_shows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'NO_SHOW')
        / NULLIF(COUNT(*) FILTER (WHERE outcome IN ('ATTENDED', 'NO_SHOW')), 0),
        1
    ) AS no_show_rate_pct
FROM v_appointments
GROUP BY 1, 2
ORDER BY 1;

CREATE OR REPLACE VIEW v_double_bookings AS
SELECT
    a1.provider_id,
    a1.appointment_id AS appointment_1,
    a2.appointment_id AS appointment_2,
    a1.start_datetime AS start_1,
    a2.start_datetime AS start_2
FROM fact_appointments a1
JOIN fact_appointments a2
    ON a1.provider_id = a2.provider_id
    AND a1.appointment_id < a2.appointment_id
    AND a1.start_datetime < a2.start_datetime + MAKE_INTERVAL(mins => a2.duration_minutes)
    AND a2.start_datetime < a1.start_datetime + MAKE_INTERVAL(mins => a1.duration_minutes)
WHERE a1.status = 'SCHEDULED' AND a2.status = 'SCHEDULED';

CREATE OR REPLACE VIEW v_data_quality AS
SELECT 'messages_loaded' AS metric, COUNT(*)::numeric AS value FROM fact_appointment_events
UNION ALL
SELECT 'messages_rejected', COUNT(*) FROM rejected_messages
UNION ALL
SELECT 'rejection_rate_pct', ROUND(
    100.0 * (SELECT COUNT(*) FROM rejected_messages)
    / NULLIF((SELECT COUNT(*) FROM rejected_messages) + (SELECT COUNT(*) FROM fact_appointment_events), 0), 1)
UNION ALL
SELECT 'appointments_without_patient', COUNT(*) FROM fact_appointments WHERE patient_id IS NULL
UNION ALL
SELECT 'patients_missing_birth_date_pct', ROUND(100.0 * COUNT(*) FILTER (WHERE birth_date IS NULL) / NULLIF(COUNT(*), 0), 1)
FROM dim_patient
UNION ALL
SELECT 'patients_missing_name_pct', ROUND(100.0 * COUNT(*) FILTER (WHERE family_name IS NULL) / NULLIF(COUNT(*), 0), 1)
FROM dim_patient;

CREATE OR REPLACE VIEW v_rejection_reasons AS
SELECT
    SPLIT_PART(error, ':', 1) AS reason,
    COUNT(*) AS messages
FROM rejected_messages
GROUP BY 1
ORDER BY messages DESC;
