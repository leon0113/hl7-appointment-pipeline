import argparse
from pathlib import Path

from pipeline.db import connect


def split_statements(sql: str) -> list[tuple[str, str]]:
    statements = []
    for chunk in sql.split(";"):
        lines = [line for line in chunk.splitlines() if line.strip() and not line.strip().startswith("--")]
        if lines:
            title = next((line.strip("- ").strip() for line in chunk.splitlines() if line.strip().startswith("--")), "")
            statements.append((title, "\n".join(lines)))
    return statements


def print_table(columns: list[str], rows: list[tuple]) -> None:
    widths = [max(len(str(value)) for value in [column, *(row[i] for row in rows)]) for i, column in enumerate(columns)]
    print("  ".join(column.ljust(width) for column, width in zip(columns, widths)))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(str(value).ljust(width) for value, width in zip(row, widths)))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run every statement in a SQL file and print the results.")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()

    with connect() as conn:
        for title, statement in split_statements(args.path.read_text(encoding="utf-8")):
            cursor = conn.execute(statement)
            if cursor.description is None:
                continue
            print(f"\n== {title}")
            print_table([column.name for column in cursor.description], cursor.fetchall())


if __name__ == "__main__":
    main()
