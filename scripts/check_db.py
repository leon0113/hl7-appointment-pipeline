import os

import psycopg
from dotenv import load_dotenv

load_dotenv()



def get_database_url() -> str:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return database_url




def main() -> None:
    with psycopg.connect(get_database_url(), connect_timeout=10) as conn:
        db_name, db_user, version = conn.execute(
            "SELECT current_database(), current_user, version()"
        ).fetchone()

    print(f"database: {db_name}")
    print(f"user: {db_user}")
    print(f"server: {version.split(',')[0]}")


if __name__ == "__main__":
    main()