import psycopg
from fastapi import Depends, FastAPI

from api.deps import get_conn
from api.routes import analytics, appointments, parse

app = FastAPI(
    title="HL7 Appointment Pipeline API",
    description="Parse HL7 v2 SIU scheduling messages, load them into PostgreSQL and query appointment analytics.",
    version="1.0.0",
)

app.include_router(parse.router)
app.include_router(appointments.router)
app.include_router(analytics.router)


@app.get("/health", tags=["Health"])
def health(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    conn.execute("SELECT 1")
    return {"status": "ok", "database": "connected"}
