-- 1. Row counts per table
SELECT 'dim_patient' AS table_name, COUNT(*) AS row_count FROM dim_patient
UNION ALL SELECT 'dim_provider', COUNT(*) FROM dim_provider
UNION ALL SELECT 'dim_department', COUNT(*) FROM dim_department
UNION ALL SELECT 'fact_appointments', COUNT(*) FROM fact_appointments
UNION ALL SELECT 'fact_appointment_events', COUNT(*) FROM fact_appointment_events
UNION ALL SELECT 'rejected_messages', COUNT(*) FROM rejected_messages;

-- 2. Current status distribution
SELECT status, COUNT(*) AS appointments
FROM fact_appointments
GROUP BY status
ORDER BY appointments DESC;

-- 3. Events by trigger
SELECT trigger_event, event_type, COUNT(*) AS events
FROM fact_appointment_events
GROUP BY trigger_event, event_type
ORDER BY trigger_event;

-- 4. Out-of-order guard: every appointment must reflect its newest message (expect 0)
SELECT COUNT(*) AS stale_appointments
FROM fact_appointments fa
JOIN LATERAL (
    SELECT message_id
    FROM fact_appointment_events e
    WHERE e.appointment_id = fa.appointment_id
    ORDER BY e.message_datetime DESC
    LIMIT 1
) latest ON TRUE
WHERE latest.message_id <> fa.last_message_id;

-- 5. Messages that arrived after a newer message for the same appointment
SELECT COUNT(*) AS late_arrivals
FROM fact_appointment_events e
WHERE EXISTS (
    SELECT 1
    FROM fact_appointment_events newer
    WHERE newer.appointment_id = e.appointment_id
      AND newer.message_datetime > e.message_datetime
      AND newer.source < e.source
);

-- 6. Every event belongs to a loaded appointment (expect 0)
SELECT COUNT(*) AS orphan_events
FROM fact_appointment_events e
LEFT JOIN fact_appointments fa ON fa.appointment_id = e.appointment_id
WHERE fa.appointment_id IS NULL;
