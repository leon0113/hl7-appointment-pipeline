import argparse
from pathlib import Path

from pipeline.db import connect
from pipeline.db_loader import load_messages


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse HL7 files and load them into PostgreSQL.")
    parser.add_argument("--input", type=Path, default=Path("data/generated"))
    args = parser.parse_args()

    paths = sorted(args.input.glob("*.hl7"))
    items = [(path.name, path.read_text(encoding="utf-8")) for path in paths]

    with connect() as conn:
        result = load_messages(conn, items)

    print(f"received: {result.received}")
    print(f"parsed: {result.parsed}")
    print(f"rejected: {result.rejected}")
    print(f"new events: {result.new_events}")
    print(f"skipped (already loaded): {result.duplicates}")


if __name__ == "__main__":
    main()
