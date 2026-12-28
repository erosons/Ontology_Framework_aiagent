"""Tasks and approvals. People write here. Agents cannot."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime, timedelta

from .policy import Task

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, person TEXT NOT NULL, agent TEXT NOT NULL, purpose TEXT NOT NULL,
  projects TEXT NOT NULL, expires_at TEXT NOT NULL, open INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), action TEXT NOT NULL,
  resource TEXT NOT NULL, columns TEXT NOT NULL, policy_version TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','approved','refused')),
  UNIQUE (task_id, action, resource, columns, policy_version));
"""


class TaskStore:
    def __init__(self, path: str = ":memory:"):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._db.executescript(SCHEMA)

    def create(
        self, person: str, agent: str, purpose: str, projects: list[str], ttl: timedelta
    ) -> Task:
        task = Task(
            str(uuid.uuid4()), person, agent, purpose, frozenset(projects), datetime.now(UTC) + ttl
        )
        row = (
            task.id,
            person,
            agent,
            purpose,
            json.dumps(sorted(projects)),
            task.expires_at.isoformat(),
        )
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO tasks (id,person,agent,purpose,projects,expires_at) "
                "VALUES (?,?,?,?,?,?)",
                row,
            )
        return task

    def get(self, task_id: str) -> Task | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        return Task(
            row["id"],
            row["person"],
            row["agent"],
            row["purpose"],
            frozenset(json.loads(row["projects"])),
            datetime.fromisoformat(row["expires_at"]),
            bool(row["open"]),
        )

    def close(self, task_id: str) -> None:
        with self._lock, self._db:
            self._db.execute("UPDATE tasks SET open=0 WHERE id=?", (task_id,))

    def ask(self, task_id: str, action: str, resource: str, columns, version: str) -> dict:
        """Return the approval for this exact request, creating a pending one if needed."""
        key = (task_id, action, resource, json.dumps(sorted(columns)), version)
        with self._lock, self._db:
            self._db.execute(
                "INSERT OR IGNORE INTO approvals VALUES (?,?,?,?,?,?,'pending')",
                (str(uuid.uuid4()), *key),
            )
            return dict(
                self._db.execute(
                    "SELECT * FROM approvals WHERE task_id=? AND action=? AND resource=? "
                    "AND columns=? AND policy_version=?",
                    key,
                ).fetchone()
            )

    def status(self, task_id: str, action: str, resource: str, columns, version: str) -> str | None:
        key = (task_id, action, resource, json.dumps(sorted(columns)), version)
        with self._lock:
            row = self._db.execute(
                "SELECT status FROM approvals WHERE task_id=? AND action=? AND resource=? "
                "AND columns=? AND policy_version=?",
                key,
            ).fetchone()
        return row["status"] if row else None

    def approval(self, approval_id: str) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
        return dict(row) if row else None

    def answer(self, approval_id: str, approve: bool) -> bool:
        with self._lock, self._db:
            done = self._db.execute(
                "UPDATE approvals SET status=? WHERE id=? AND status='pending'",
                ("approved" if approve else "refused", approval_id),
            )
        return done.rowcount == 1
