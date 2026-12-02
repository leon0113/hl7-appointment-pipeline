# Design Decisions

## D-001: Package named `pipeline`, not `parser`
- **Context:** `parser` was a standard library module up to Python 3.9.
- **Decision:** Use `pipeline/` as the package name; the HL7 parser lives in `pipeline/hl7_parser.py`.
- **Consequence:** No name shadowing; imports read as `from pipeline.hl7_parser import parse_message`.


## D-002: psycopg 3 with raw SQL, no ORM
- **Context:** The analytics and upsert logic are SQL-heavy (`ON CONFLICT`, window functions).
- **Decision:** Use `psycopg` (v3) directly; no SQLAlchemy.
- **Consequence:** Every query is visible and reviewable as plain SQL; fewer dependencies.

## D-003: Single direct Neon connection
- **Context:** Neon offers pooled (`-pooler`) and direct connection strings.
- **Decision:** Use one direct `DATABASE_URL` for the loader, schema scripts and API.
- **Consequence:** Simple setup with session features available. Revisit pooling if the API needs many concurrent connections.