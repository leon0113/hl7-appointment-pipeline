from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg.types.numeric import FloatLoader

from pipeline.db import get_database_url


def get_conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(get_database_url(), connect_timeout=10, row_factory=dict_row) as conn:
        conn.adapters.register_loader("numeric", FloatLoader)
        yield conn
