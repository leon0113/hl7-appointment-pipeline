import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def get_database_url() -> str:
    load_dotenv()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return database_url


def connect() -> psycopg.Connection:
    return psycopg.connect(get_database_url(), connect_timeout=10)


def run_sql_file(conn: psycopg.Connection, name: str) -> None:
    conn.execute((SQL_DIR / name).read_text(encoding="utf-8"))
