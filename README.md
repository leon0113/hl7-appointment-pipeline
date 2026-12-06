# HL7 Appointment Pipeline

An end-to-end healthcare data pipeline that ingests **HL7 v2 SIU scheduling messages**, parses them **without any HL7 library**, loads them idempotently into **PostgreSQL**, and turns them into scheduling analytics (no-show rate, cancellation lead time, revenue impact, data quality) served through a **FastAPI** service and a **Retool** dashboard.

**Stack:** Python · FastAPI · PostgreSQL (Neon) · psycopg 3 · pytest · GitHub Actions · Docker · Coolify · Retool

**Live API:** [Swagger docs](http://gfcj7ux8usk3eso3uihxnwrv.144.126.147.89.sslip.io/docs) · [Health check](http://gfcj7ux8usk3eso3uihxnwrv.144.126.147.89.sslip.io/health)

---

## Pipeline flow

```mermaid
flowchart LR
    A[HL7 v2 SIU messages<br/>S12 S13 S14 S15 S17 S26] --> B[Parser<br/>pure Python, no HL7 lib]
    B -->|valid| C[Loader<br/>idempotent upsert]
    B -->|malformed| R[(rejected_messages)]
    C --> D[(fact_appointment_events<br/>one row per message)]
    C --> E[(fact_appointments<br/>current state)]
    C --> F[(dim_patient / dim_provider<br/>dim_department)]
    D --> V[SQL analytics views]
    E --> V
    F --> V
    R --> V
    V --> API[FastAPI service<br/>Docker on Coolify]
    V --> RT[Retool dashboard]
```

1. **Generate**: a seeded script produces 1,006 synthetic SIU messages covering 650 appointments over 12 months, including realistic data problems.
2. **Parse**: each message becomes a structured, typed object (JSON-serializable).
3. **Load**: valid messages are upserted into a star schema with an event log; invalid ones are stored with their rejection reason.
4. **Analyze**: business metrics are defined once, as SQL views.
5. **Serve**: the same views power a REST API and a Retool dashboard.

---

## 1. HL7 parser (`pipeline/hl7_parser.py`)

Written from scratch to handle the parts of HL7 v2 that break naive parsers:

| Problem | How it is handled |
|---|---|
| Segment separator is `\r`, but files often use `\n` or `\r\n` | All three are normalized before splitting |
| MSH-1 *is* the field separator, so MSH indexes shift by one | One helper, `msh_field(n)`, owns the `n - 1` offset |
| Separators are declared per message, not fixed | `\|^~\&` are read from MSH-1/MSH-2; nothing is hardcoded |
| Segments such as AIP, AIS, NTE repeat | Segments are grouped as `dict[str, list]` so none are overwritten |
| Repeating fields (`~`) and escape sequences (`\F\ \S\ \T\ \R\ \E\`) | Split in the correct order, then unescaped |
| Datetime precision varies (`YYYY` … `YYYYMMDDHHMMSS.ffff+ZZZZ`) | Converted to timezone-aware ISO datetimes |
| Start time lives in different places across versions | Fallback chain: SCH-11.4 → TQ1-7 → AIS-4 |
| Patients carry several identifiers | The MR (medical record) ID is chosen, not just the first one |

**Error vs. null rules:** a message is **rejected** when it cannot be identified, ordered or placed in time (no MSH, missing MSH-7/9/10, non-SIU, unknown trigger, no SCH, no appointment ID or start time, malformed datetime). Missing **optional** data (PID, AIP, AIL, DOB, name) becomes `null`, and the message is still loaded.

**Event mapping**

| Trigger | Event | Appointment status |
|---|---|---|
| S12 | BOOKED | SCHEDULED |
| S13 | RESCHEDULED | SCHEDULED |
| S14 | MODIFIED | SCHEDULED |
| S15 | CANCELLED | CANCELLED |
| S17 | DELETED | DELETED (excluded from metrics) |
| S26 | NO_SHOW | NO_SHOW |

---

## 2. Data model and loading (`sql/01_schema.sql`, `pipeline/db_loader.py`)

```
dim_patient ──┐
dim_provider ─┼──▶ fact_appointments        one row per appointment (latest state)
dim_department┘           ▲
                          │ appointment_id
fact_appointment_events   one row per message (full history, keyed by MSH-10)
rejected_messages         raw message + rejection reason
```

The loader is safe against the problems a real feed has:

| Guarantee | Mechanism |
|---|---|
| **Duplicates** are ignored | `INSERT … ON CONFLICT (message_id) DO NOTHING` |
| **Out-of-order** messages never overwrite newer data | Upsert guarded by `WHERE EXCLUDED.last_message_datetime > fact_appointments.last_message_datetime` |
| Missing segments never erase known values | `COALESCE(EXCLUDED.x, existing.x)` |
| **Idempotent**: re-running changes nothing | All of the above, inside one transaction |

Verified on the generated feed: 1,006 messages → 952 parsed, 54 rejected, 943 events (9 duplicates skipped), 627 appointments; a second run adds 0 rows; 0 stale appointments despite late arrivals.

---

## 3. Analytics (`sql/02_analytics_views.sql`)

All metrics are SQL views, so the API and the dashboard always agree. Techniques used: conditional aggregation (`FILTER`), window functions (`LAG`, `SUM() OVER ()`), `DISTINCT ON`, self-joins for interval overlap, and time-zone-aware bucketing.

| Metric | Definition | Result |
|---|---|---|
| No-show rate | no-shows ÷ (attended + no-shows) | **9.2%** |
| Cancellation rate | cancelled ÷ all non-deleted appointments | 17.6% |
| Reschedule rate | appointments with at least one S13 ÷ all | 10.5% |
| Late cancellations | cancelled < 24 h before start | **41%** of cancellations |
| No-show lost revenue | no-shows × department visit value (illustrative) | **$5,485** |
| Booked-time utilization | attended minutes ÷ booked minutes, per provider | 84–98% |
| Double bookings | overlapping scheduled appointments, same provider | 4 |
| Rejection rate | rejected ÷ received messages | 5.4% |

**What the pipeline surfaces** (synthetic data, so the patterns are illustrative):
- 41% of cancellations arrive less than a day ahead, when a slot is hard to refill: a case for 48-hour reminders and a waitlist.
- Orthopedics loses the most revenue to no-shows because of its higher visit value.
- No-shows cluster early in the week (Mon 14.3%, Tue 12.3% vs. Wed 4.2%), which suggests where reminders should focus.
- Four double bookings point to a missing overlap check at scheduling time.

---

## 4. API (`api/`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Database connectivity check |
| POST | `/parse` | HL7 message → JSON (no database write) |
| POST | `/parse-and-load` | Parse and load; returns `loaded` / `duplicate`, or 422 with the reason |
| GET | `/appointments` | Filter by status, provider, department and date range, with pagination |
| GET | `/appointments/{id}` | One appointment with its full event history |
| GET | `/analytics/summary` | KPIs, monthly trend, departments, providers, lead time, weekday, double bookings |
| GET | `/analytics/data-quality` | Data-quality metrics and rejection reasons |

Request body: `{"message": "MSH|^~\\&|...\rSCH|...\rPID|..."}`

---

## 5. Quality and delivery

- **56 pytest tests** across valid, missing-field and malformed messages, plus API tests; ~98% coverage of the parser package.
- **GitHub Actions** runs the suite on every push with a coverage gate (≥ 90%).
- **Docker**: slim Python 3.11 image, non-root user, health check; no secrets or test data in the image.
- **Coolify** builds the image from this repository and injects `DATABASE_URL` at runtime.

---

## Run it locally

```bash
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash; use .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
cp .env.example .env                 # set DATABASE_URL to your PostgreSQL connection string

pytest -q                                      # 56 tests
python -m scripts.generate_messages            # 1,006 synthetic messages → data/generated/
python -m scripts.check_generated              # parse-only summary
python -m scripts.init_db --reset              # tables + analytics views
python -m scripts.load_messages                # parse and load (safe to re-run)
python -m scripts.run_sql sql/05_report.sql    # print every metric
uvicorn api.main:app --reload                  # http://127.0.0.1:8000/docs
```

---

## Project structure

```
pipeline/         parser, models, database loader
api/              FastAPI app and routes
sql/              schema, analytics views, validation and report queries
scripts/          generator, loader, database and SQL utilities
tests/            pytest suite (valid / missing / malformed / API)
sample_messages/  hand-written lifecycle: book → modify → cancel
data/generated/   1,006 synthetic messages (seed 42)
DECISIONS.md      design decisions and their reasoning
Dockerfile        production image
```

Every non-obvious choice (error vs. null, status source of truth, metric definitions, loading guarantees) is recorded in [`DECISIONS.md`](DECISIONS.md).

---

## Data note

All data is **synthetic**, generated by a seeded Python script (`seed=42`) with realistic rates (cancellations, no-shows, reschedules) and deliberate data-quality problems: 5% malformed, 1% duplicates, 3% late arrivals, plus missing PID, DOB and names. No real patient data is used. Department visit values are illustrative estimates.

The demo API runs over HTTP on a free `sslip.io` hostname; a production deployment would use a custom domain with TLS.

---

## Roadmap

- Retool Workflow: webhook → `/parse-and-load` → email on cancellations and on rejected messages *(in progress)*
- API key on write endpoints
- Custom domain with HTTPS
