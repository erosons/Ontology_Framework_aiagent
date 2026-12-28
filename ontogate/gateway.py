"""The enforcement point. Every agent request passes through `request`."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from .backends import Backend
from .decision import Decision, Effect
from .identity import AuthenticationError, Identity, TokenVerifier
from .ledger import Ledger
from .policy import PolicyEngine, Task
from .store import TaskStore

DEFAULT_ROWS = 1000
MAX_TASK = timedelta(hours=24)


class NotAllowed(Exception):
    """A person tried something they may not do."""


@dataclass(frozen=True)
class AccessResult:
    decision: Decision
    rows: list[dict] = field(default_factory=list)
    approval_id: str | None = None


class Gateway:
    def __init__(
        self,
        engine: PolicyEngine,
        verifier: TokenVerifier,
        tasks: TaskStore,
        ledger: Ledger,
        backend: Backend,
    ):
        self.engine, self.verifier = engine, verifier
        self.tasks, self.ledger, self._backend = tasks, ledger, backend

    # --- Steps only a person can take ---

    def open_task(
        self,
        person_token: str,
        agent: str,
        purpose: str,
        projects: list[str],
        ttl: timedelta = timedelta(hours=1),
    ) -> Task:
        who = self.verifier.verify(person_token, "person")
        spec = self.engine.agents.get(agent, {})
        if who.person not in self.engine.people:
            raise NotAllowed("The person is not known.")
        if not self.engine.agent_active(agent) or purpose not in spec.get("purposes", ()):
            raise NotAllowed("The agent is not approved for this purpose.")
        if not projects or not timedelta(0) < ttl <= MAX_TASK:
            raise NotAllowed("A task needs at least one project and a limit of 24 hours or less.")
        known = {r.project for r in self.engine.resources.values()}
        if not set(projects) <= known:
            raise NotAllowed("The task names an unknown project.")
        task = self.tasks.create(who.person, agent, purpose, projects, ttl)
        self.ledger.append(
            {
                "event": "task_opened",
                "person": who.person,
                "agent": agent,
                "task": task.id,
                "purpose": purpose,
                "projects": sorted(projects),
            }
        )
        return task

    def _own_task(self, person_token: str, task_id: str) -> tuple[Identity, Task]:
        who = self.verifier.verify(person_token, "person")
        task = self.tasks.get(task_id)
        if task is None or task.person != who.person:
            raise NotAllowed("Only the person who opened the task may do this.")
        return who, task

    def close_task(self, person_token: str, task_id: str) -> None:
        who, task = self._own_task(person_token, task_id)
        self.tasks.close(task.id)
        self.ledger.append({"event": "task_closed", "person": who.person, "task": task.id})

    def answer(self, person_token: str, approval_id: str, approve: bool) -> None:
        item = self.tasks.approval(approval_id)
        if item is None:
            raise NotAllowed("There is no such request.")
        who, task = self._own_task(person_token, item["task_id"])
        # Record the intent first, so no approval can take effect without an entry.
        self.ledger.append(
            {
                "event": "approval_answered",
                "person": who.person,
                "task": task.id,
                "approval": approval_id,
                "resource": item["resource"],
                "approve": approve,
            }
        )
        if not self.tasks.answer(approval_id, approve):
            raise NotAllowed("This request was already answered.")

    # --- The only path from an agent to data ---

    def request(
        self,
        agent_token: str,
        resource: str,
        columns: list[str],
        action: str = "read",
        limit: int = DEFAULT_ROWS,
    ) -> AccessResult:
        try:
            who = self.verifier.verify(agent_token, "agent")
        except AuthenticationError:
            self.ledger.append({"event": "request", "effect": "deny", "code": "not_authenticated"})
            raise
        wanted = tuple(dict.fromkeys(columns))
        version = self.engine.version
        key = (who.task_id, action, resource, wanted, version)
        decision = self.engine.decide(
            person=who.person,
            agent=who.agent,
            task=self.tasks.get(who.task_id),
            action=action,
            resource=resource,
            columns=wanted,
            approved=self.tasks.status(*key) == "approved",
        )
        approval_id = None
        if decision.effect is Effect.ASK:
            item = self.tasks.ask(*key)
            approval_id = item["id"]
            if item["status"] == "refused":
                decision = Decision(Effect.DENY, "person_refused", "The person refused this.")
                approval_id = None
        seq = self.ledger.append(
            {
                "event": "request",
                "person": who.person,
                "agent": who.agent,
                "task": who.task_id,
                "token": who.token_id,
                "action": action,
                "resource": resource,
                "columns": list(wanted),
                "effect": decision.effect.value,
                "code": decision.code,
                "data_classes": list(decision.data_classes),
                "policy": version,
                "agent_version": str(self.engine.agents.get(who.agent, {}).get("version", "")),
            }
        )
        if decision.effect is not Effect.ALLOW:
            return AccessResult(decision, approval_id=approval_id)
        # The decision is on record before any data opens. Reading is the only action a
        # policy can grant, which PolicyEngine checks at start.
        cap = min(max(int(limit), 1), decision.max_rows or DEFAULT_ROWS)
        try:
            rows = self._backend.read(self.engine.resources[resource].table, wanted, cap)
        except Exception as exc:
            self.ledger.append({"event": "failed", "request": seq, "error": type(exc).__name__})
            raise
        for row in rows:
            for column in decision.masked_columns:
                row[column] = "***" if row[column] is not None else None
        self.ledger.append(
            {
                "event": "opened",
                "request": seq,
                "rows": len(rows),
                "masked": list(decision.masked_columns),
            }
        )
        return AccessResult(decision, rows)
