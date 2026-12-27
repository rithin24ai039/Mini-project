"""Small PostgreSQL adapter for the existing ledger SQL.

Uses Supabase's PostgreSQL connection directly. It intentionally supports only
the subset of sqlite-style operations used by this application.
"""
import os
import re
from contextlib import contextmanager

import psycopg
from psycopg.rows import tuple_row


class Row:
    def __init__(self, values, columns):
        self._values = tuple(values)
        self._columns = tuple(columns)
        self._index = {name: i for i, name in enumerate(self._columns)}

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return self._values[self._index[key]]

    def __iter__(self):
        return iter(self._columns)

    def __len__(self):
        return len(self._columns)

    def keys(self):
        return self._columns


class Cursor:
    def __init__(self, cursor):
        self._cursor = cursor
        self.rowcount = cursor.rowcount

    def _row(self, value):
        if value is None:
            return None
        return Row(value, [c.name for c in self._cursor.description])

    def fetchone(self):
        return self._row(self._cursor.fetchone())

    def fetchall(self):
        return [self._row(row) for row in self._cursor.fetchall()]

    def __iter__(self):
        for row in self._cursor:
            yield self._row(row)


class Connection:
    def __init__(self, connection):
        self._connection = connection

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self._connection.commit()
        else:
            self._connection.rollback()
        self._connection.close()
        return False

    def execute(self, sql, params=()):
        statement = sql.strip()
        if statement.upper().startswith("PRAGMA "):
            return Cursor(self._connection.execute("SELECT 1"))
        statement = re.sub(r"^BEGIN\\s+IMMEDIATE$", "BEGIN", statement, flags=re.I)
        statement = statement.replace("?", "%s")
        return Cursor(self._connection.execute(statement, params))

    def executemany(self, sql, params):
        return Cursor(self._connection.cursor().executemany(sql.replace("?", "%s"), params))


@contextmanager
def connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not configured on the backend.")
    connection = psycopg.connect(url, row_factory=tuple_row, connect_timeout=15)
    try:
        yield Connection(connection)
    except Exception:
        connection.rollback()
        connection.close()
        raise
    else:
        connection.commit()
        connection.close()
