DROP VIEW IF EXISTS
    v_rejection_reasons, v_data_quality, v_double_bookings, v_no_show_by_weekday,
    v_cancellation_lead_time, v_provider_utilization, v_department_metrics,
    v_monthly_trend, v_kpi_summary, v_cancellations, v_appointments, v_reporting_period
CASCADE;

DROP TABLE IF EXISTS
    fact_appointment_events,
    fact_appointments,
    rejected_messages,
    dim_patient,
    dim_provider,
    dim_department
CASCADE;
