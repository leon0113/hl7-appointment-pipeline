# Design Decisions

## D-001: Package named `pipeline`, not `parser`
- **Context:** `parser` was a standard library module up to Python 3.9.
- **Decision:** Use `pipeline/` as the package name; the HL7 parser lives in `pipeline/hl7_parser.py`.
- **Consequence:** No name shadowing; imports read as `from pipeline.hl7_parser import parse_message`.