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


## D-004: Sample files use LF; parser accepts CR, LF and CRLF
- **Context:** HL7 v2 specifies CR as the segment separator, but editors and Git on Windows rewrite line endings.
- **Decision:** Store sample `.hl7` files with LF and mark them `-text` in `.gitattributes`. The parser normalises all three line endings.
- **Consequence:** Files stay readable and editable; tests include a CR-only message to prove standard input works.



## D-005: Fail fast on structural errors
- **Context:** Some problems mean the input is not a usable HL7 message; others are just missing optional data.
- **Decision:** Raise `ValueError` for an empty message, a first segment other than MSH, or an invalid segment ID. Missing segments are handled later as nulls, not errors (see D-006).
- **Consequence:** Malformed input is rejected early with a clear reason, which the loader stores in the rejected-messages table.