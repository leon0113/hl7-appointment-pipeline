import psycopg
from fastapi import APIRouter, Depends

from api.deps import get_conn

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _all(conn: psycopg.Connection, view: str) -> list[dict]:
    return conn.execute(f"SELECT * FROM {view}").fetchall()


@router.get("/summary")
def summary(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    return {
        "kpis": conn.execute("SELECT * FROM v_kpi_summary").fetchone(),
        "monthly_trend": _all(conn, "v_monthly_trend"),
        "departments": _all(conn, "v_department_metrics"),
        "providers": _all(conn, "v_provider_utilization"),
        "cancellation_lead_time": _all(conn, "v_cancellation_lead_time"),
        "no_show_by_weekday": _all(conn, "v_no_show_by_weekday"),
        "double_bookings": _all(conn, "v_double_bookings"),
    }


@router.get("/data-quality")
def data_quality(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    return {
        "metrics": {row["metric"]: row["value"] for row in _all(conn, "v_data_quality")},
        "rejection_reasons": _all(conn, "v_rejection_reasons"),
    }
