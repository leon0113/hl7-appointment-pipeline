-- KPI summary
SELECT * FROM v_kpi_summary;

-- Monthly trend
SELECT * FROM v_monthly_trend;

-- Department metrics
SELECT * FROM v_department_metrics;

-- Provider booked-time utilization
SELECT * FROM v_provider_utilization;

-- Cancellation lead time
SELECT * FROM v_cancellation_lead_time;

-- No-show rate by weekday
SELECT * FROM v_no_show_by_weekday;

-- Double bookings
SELECT COUNT(*) AS double_bookings FROM v_double_bookings;

-- Data quality
SELECT * FROM v_data_quality;

-- Rejection reasons
SELECT * FROM v_rejection_reasons;
