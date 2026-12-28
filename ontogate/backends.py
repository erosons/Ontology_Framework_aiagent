"""Data access. Only the gate holds a backend. The agent never receives a connection."""

from __future__ import annotations

import re
import sqlite3
import threading
from typing import Protocol

PART = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


class Backend(Protocol):
    def read(self, table: str, columns: tuple[str, ...], limit: int) -> list[dict]: ...


def _names(table: str, columns: tuple[str, ...]) -> None:
    for part in (*table.split("."), *columns):
        if not PART.match(part):
            raise ValueError(f"unsafe name: {part!r}")


class SQLiteBackend:
    """Local data for the demonstration and tests. Uses the last part of the table name."""

    def __init__(self, connection: sqlite3.Connection):
        self._db = connection
        self._lock = threading.Lock()

    def read(self, table: str, columns: tuple[str, ...], limit: int) -> list[dict]:
        _names(table, columns)
        fields = ", ".join(f'"{c}"' for c in columns)
        name = table.split(".")[-1]
        sql = f'SELECT {fields} FROM "{name}" LIMIT ?'  # noqa: S608 - names are checked above
        with self._lock:
            rows = self._db.execute(sql, (int(limit),)).fetchall()
        return [dict(zip(columns, row, strict=True)) for row in rows]


class DatabricksBackend:
    """Reads through a Databricks SQL connection that the caller supplies.

    Unity Catalog permissions still apply to that connection. Tested here with a
    stand-in connection only, not against a live workspace.
    """

    def __init__(self, connection):
        self._connection = connection

    def read(self, table: str, columns: tuple[str, ...], limit: int) -> list[dict]:
        _names(table, columns)
        fields = ", ".join(f"`{c}`" for c in columns)
        name = ".".join(f"`{p}`" for p in table.split("."))
        sql = f"SELECT {fields} FROM {name} LIMIT {int(limit)}"  # noqa: S608 - names are checked
        with self._connection.cursor() as cursor:
            cursor.execute(sql)
            return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
