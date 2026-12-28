"""Accounting: a linked, append-only record.

Each entry holds a digest of the entry before it. That exposes edits, deletions, and
reordering. The newest digest is also written to a separate anchor, which exposes a
shortened or fully rewritten record. Keep the anchor on a system that administrators
of the record cannot change.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

START = "0" * 64


class Anchor(Protocol):
    def write(self, seq: int, digest: str) -> None: ...
    def latest(self) -> tuple[int, str]: ...


class MemoryAnchor:
    def __init__(self):
        self._last = (0, START)

    def write(self, seq: int, digest: str) -> None:
        self._last = (seq, digest)

    def latest(self) -> tuple[int, str]:
        return self._last


class FileAnchor:
    """Append-only text file, for demonstrations."""

    def __init__(self, path: str | Path):
        self._path = Path(path)

    def write(self, seq: int, digest: str) -> None:
        with self._path.open("a", encoding="ascii") as file:
            file.write(f"{seq} {digest}\n")

    def latest(self) -> tuple[int, str]:
        if not self._path.exists():
            return 0, START
        lines = self._path.read_text(encoding="ascii").split("\n")
        filled = [line for line in lines if line]
        if not filled:
            return 0, START
        seq, digest = filled[-1].split(" ")
        return int(seq), digest


class Ledger:
    def __init__(self, path: str = ":memory:", anchor: Anchor | None = None):
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._lock = threading.RLock()
        self.anchor = anchor or MemoryAnchor()
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS ledger (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, "
            "previous TEXT NOT NULL, digest TEXT NOT NULL)"
        )

    @staticmethod
    def digest(seq: int, previous: str, body: str) -> str:
        return hashlib.sha256(f"{seq}\n{previous}\n{body}".encode()).hexdigest()

    def append(self, entry: dict) -> int:
        body = json.dumps(
            {"time": datetime.now(UTC).isoformat(), **entry}, sort_keys=True, separators=(",", ":")
        )
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT seq, digest FROM ledger ORDER BY seq DESC LIMIT 1"
                ).fetchone()
                seq, previous = (row[0] + 1, row[1]) if row else (1, START)
                digest = self.digest(seq, previous, body)
                self._db.execute(
                    "INSERT INTO ledger VALUES (?,?,?,?)", (seq, body, previous, digest)
                )
                self.anchor.write(seq, digest)
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
        return seq

    def entries(self, **match: object) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT seq, body FROM ledger ORDER BY seq").fetchall()
        items = [{"seq": seq, **json.loads(body)} for seq, body in rows]
        return [i for i in items if all(i.get(k) == v for k, v in match.items())]

    def verify(self) -> list[str]:
        """Return every problem found. An empty list means the record is intact."""
        with self._lock:
            rows = self._db.execute("SELECT * FROM ledger ORDER BY seq").fetchall()
            anchored = self.anchor.latest()
        problems, previous, expected = [], START, 1
        for seq, body, prior, digest in rows:
            if seq != expected:
                problems.append(f"entry {expected} is missing")
            if prior != previous:
                problems.append(f"entry {seq} does not follow the entry before it")
            if digest != self.digest(seq, prior, body):
                problems.append(f"entry {seq} was changed")
            previous, expected = digest, seq + 1
        if (expected - 1, previous) != anchored:
            problems.append("the record does not match its separate anchor")
        return problems
