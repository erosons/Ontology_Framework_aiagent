"""The decision layer. It answers allow, ask, or deny in one fixed, documented order."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

from .decision import Decision, Effect
from .ontology import Ontology

SUPPORTED_ACTIONS = {"read"}  # an action needs enforcement code before a policy may grant it


class PolicyError(ValueError):
    """The policy or catalog is inconsistent. The gate must not start."""


@dataclass(frozen=True)
class Resource:
    name: str
    table: str
    data_class: str | None
    project: str
    columns: dict[str, str | None]

    def class_of(self, column: str) -> str | None:
        return self.columns[column] or self.data_class


@dataclass(frozen=True)
class Task:
    id: str
    person: str
    agent: str
    purpose: str
    projects: frozenset[str]
    expires_at: datetime
    open: bool = True


class PolicyEngine:
    def __init__(self, ontology: Ontology, policy: dict, catalog: dict):
        self.ontology = ontology
        self.people = policy.get("people", {})
        self.roles = policy.get("roles", {})
        self.agents = policy.get("agents", {})
        self.purposes = policy.get("purposes", {})
        self.resources = {
            name: Resource(
                name=name,
                table=item["table"],
                data_class=item.get("class"),
                project=item["project"],
                columns=dict(item["columns"]),
            )
            for name, item in catalog["resources"].items()
        }
        self._check()
        parents = {n: sorted(c.parents) for n, c in sorted(ontology.classes.items())}
        text = json.dumps([policy, catalog, parents], sort_keys=True, default=str)
        self.version = hashlib.sha256(text.encode()).hexdigest()[:16]

    @classmethod
    def load(cls, folder: str | Path) -> PolicyEngine:
        base = Path(folder)
        return cls(
            Ontology.from_turtle(base / "ontology.ttl"),
            yaml.safe_load((base / "policy.yaml").read_text(encoding="utf-8")),
            yaml.safe_load((base / "catalog.yaml").read_text(encoding="utf-8")),
        )

    def _check(self) -> None:
        """Refuse to start on a typo. A misspelled prohibition would otherwise do nothing."""

        def known(names, where):
            for name in names or ():
                if name not in self.ontology.classes:
                    raise PolicyError(f"{where} uses an unknown data class: {name}")

        for name, role in self.roles.items():
            known(role.get("may_read"), f"role {name}")
        for name, purpose in self.purposes.items():
            for key in ("needs", "prohibits", "mask"):
                known(purpose.get(key), f"purpose {name}")
            if not purpose.get("needs"):
                raise PolicyError(f"purpose {name} does not say what data it needs")
        for name, person in self.people.items():
            for role in person.get("roles", ()):
                if role not in self.roles:
                    raise PolicyError(f"person {name} has an unknown role: {role}")
        for name, agent in self.agents.items():
            if not agent.get("owner"):
                raise PolicyError(f"agent {name} has no owner")
            unsupported = set(agent.get("actions", ())) - SUPPORTED_ACTIONS
            if unsupported:
                raise PolicyError(f"agent {name} has unsupported actions: {sorted(unsupported)}")
            for purpose in agent.get("purposes", ()):
                if purpose not in self.purposes:
                    raise PolicyError(f"agent {name} has an unknown purpose: {purpose}")
        for res in self.resources.values():
            known([c for c in (res.data_class, *res.columns.values()) if c], f"resource {res.name}")

    def agent_active(self, name: str, today: date | None = None) -> bool:
        agent = self.agents.get(name)
        if not agent or agent.get("status") != "active":
            return False
        review = agent.get("review_by")
        return review is None or review >= (today or datetime.now(UTC).date())

    def _may_read(self, person: str, kinds: frozenset[str]) -> bool:
        roles = self.people.get(person, {}).get("roles", ())
        return any(kinds & set(self.roles[r].get("may_read", ())) for r in roles)

    def decide(
        self,
        *,
        person: str,
        agent: str,
        task: Task | None,
        action: str,
        resource: str,
        columns: tuple[str, ...],
        approved: bool = False,
        now: datetime | None = None,
    ) -> Decision:
        """Decide one request. `approved` clears an ask. It can never clear a deny."""
        now = now or datetime.now(UTC)

        def deny(code: str, reason: str) -> Decision:
            return Decision(Effect.DENY, code, reason)

        # 1. Identity and task
        if person not in self.people:
            return deny("unknown_person", "The person is not known.")
        if not self.agent_active(agent, now.date()):
            return deny("inactive_agent", "The agent is not registered, active, and reviewed.")
        if task is None or task.person != person or task.agent != agent:
            return deny("task_mismatch", "The task does not belong to this person and agent.")
        if not task.open or task.expires_at <= now:
            return deny("task_closed", "The task is closed or expired.")

        # 2. The data must be known and classified
        res = self.resources.get(resource)
        if res is None:
            return deny("unknown_resource", "The resource is not in the catalog.")
        if not columns or any(c not in res.columns for c in columns):
            return deny("unknown_column", "The request names no column, or an unknown one.")
        classes = {c: res.class_of(c) for c in columns}
        kinds = {c: self.ontology.kinds(k) if k else frozenset() for c, k in classes.items()}
        if not all(kinds.values()):
            return deny("unclassified", "Some of the data has no classification.")

        # 3. The person's own access is the ceiling
        if not all(self._may_read(person, k) for k in kinds.values()):
            return deny("person_not_allowed", "The person may not read this data.")

        # 4. The agent's approval
        spec = self.agents[agent]
        if action not in spec.get("actions", ()):
            return deny("action_not_allowed", "The agent may not take this action.")
        if task.purpose not in spec.get("purposes", ()):
            return deny("purpose_not_allowed", "The agent is not approved for this purpose.")

        # 5. Prohibitions win over needs and approvals
        purpose = self.purposes[task.purpose]
        prohibited = set(purpose.get("prohibits") or ())
        if any(k & prohibited for k in kinds.values()):
            return deny("purpose_prohibits", "The purpose prohibits this type of data.")

        # 6. Purpose and task fit
        masked = set(purpose.get("mask") or ())
        found = tuple(sorted({k for k in classes.values() if k}))
        limits = {
            "masked_columns": tuple(c for c in columns if kinds[c] & masked),
            "max_rows": purpose.get("max_rows"),
            "data_classes": found,
        }
        if not approved:
            if not all(k & set(purpose["needs"]) for k in kinds.values()):
                return Decision(
                    Effect.ASK, "not_needed", "The purpose does not call for this data.", **limits
                )
            if res.project not in task.projects:
                return Decision(
                    Effect.ASK, "outside_task", "The data is outside the approved task.", **limits
                )
        code = "approved" if approved else "all_agree"
        return Decision(
            Effect.ALLOW, code, "Person, agent, purpose, and task agree.", **limits
        )
