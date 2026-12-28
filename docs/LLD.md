# Low-level design

## Modules

| Module | Contents |
|---|---|
| `ontology.py` | `Ontology.from_turtle`, `kinds(name)`: a class and all its parents |
| `policy.py` | `PolicyEngine.decide`, `Resource`, `Task`, checks at start |
| `identity.py` | `TokenVerifier`, and a demonstration `TokenIssuer` |
| `store.py` | `TaskStore`: tasks and approvals in SQLite |
| `ledger.py` | `Ledger`, `FileAnchor`, `verify()` |
| `gateway.py` | `Gateway`: the only code that holds a backend |
| `backends.py` | `SQLiteBackend`, `DatabricksBackend` |
| `api.py` | HTTP interface |
| `adapters/` | Apache Ossie and Databricks tags |

```mermaid
classDiagram
  class Gateway {
    +open_task(person_token, agent, purpose, projects)
    +close_task(person_token, task_id)
    +answer(person_token, approval_id, approve)
    +request(agent_token, resource, columns, action, limit)
  }
  class PolicyEngine {
    +version
    +decide(person, agent, task, action, resource, columns, approved)
  }
  class Ontology {
    +kinds(name)
  }
  class TokenVerifier {
    +verify(token, kind)
    +revoke(token_id)
  }
  class Ledger {
    +append(entry)
    +verify()
  }
  class Backend {
    +read(table, columns, limit)
  }
  Gateway --> PolicyEngine
  Gateway --> TokenVerifier
  Gateway --> TaskStore
  Gateway --> Ledger
  Gateway --> Backend
  PolicyEngine --> Ontology
```

## Decision order

The engine stops at the first match. The order is part of the design, so change it only with new tests.

| Step | Check | Result if it fails | Code |
|---|---|---|---|
| 1 | Person is known | deny | `unknown_person` |
| 2 | Agent is registered, active, and inside its review date | deny | `inactive_agent` |
| 3 | Task belongs to this person and agent | deny | `task_mismatch` |
| 4 | Task is open and not expired | deny | `task_closed` |
| 5 | Resource and every column are in the catalog | deny | `unknown_resource`, `unknown_column` |
| 6 | Every column has a class | deny | `unclassified` |
| 7 | Person's role may read every class | deny | `person_not_allowed` |
| 8 | Agent may take the action | deny | `action_not_allowed` |
| 9 | Agent is approved for the purpose | deny | `purpose_not_allowed` |
| 10 | Purpose prohibits none of the classes | deny | `purpose_prohibits` |
| 11 | Purpose needs every class | ask | `not_needed` |
| 12 | Resource is in one of the task's projects | ask | `outside_task` |
| 13 | Everything agrees | allow | `all_agree`, `approved` |

A recorded approval skips steps 11 and 12 only. If the person refuses, the answer becomes a deny with the code `person_refused`.

A check passes for a class when the class **or any of its parents** appears in the rule. One column that fails holds the whole request, so an agent cannot hide a sensitive column among ordinary ones.

## Data model

```mermaid
erDiagram
  TASK ||--o{ APPROVAL : "may need"
  TASK ||--o{ LEDGER_ENTRY : "is recorded in"
  TASK {
    text id PK
    text person
    text agent
    text purpose
    json projects
    time expires_at
    bool open
  }
  APPROVAL {
    text id PK
    text task_id FK
    text action
    text resource
    json columns
    text policy_version
    text status
  }
  LEDGER_ENTRY {
    int seq PK
    json body
    text previous
    text digest
  }
```

An approval is unique for one task, action, resource, set of columns, and policy version. A wider request or a changed policy needs a new answer.

## Token

Ed25519 signature, algorithm fixed to `EdDSA`.

| Claim | Person token | Agent token |
|---|---|---|
| `kind` | `person` | `agent` |
| `sub` | person | person the agent acts for |
| `act.sub` | none | agent |
| `task` | none | task identifier |
| `iss`, `aud`, `iat`, `exp`, `jti` | required | required |

Default life is 30 minutes for a person and 10 minutes for an agent. Revoked token identifiers are held in memory in 0.1. Closing a task also ends access.

## Record

`digest = SHA-256(sequence, previous digest, body)`. The newest pair of sequence and digest also goes to the anchor.

| Change | Found by |
|---|---|
| Edited entry | Its digest no longer matches |
| Missing or reordered entry | The sequence or link breaks |
| Shortened record | The anchor points past the end |
| Complete rewrite with new digests | The anchor does not match |

If the last write to the anchor succeeds but the record fails to save, `verify()` reports a mismatch. That is intended, because someone should look.

## HTTP interface

| Call | Token | Purpose |
|---|---|---|
| `POST /tasks` | person | Open a task. Returns a token for the agent |
| `DELETE /tasks/{id}` | person | Close a task |
| `POST /approvals/{id}` | person | Approve or refuse an ask |
| `POST /requests` | agent | Ask for columns from one resource |

A deny or an ask returns status 200 with the decision, because the gate worked as designed. Status 401 means the token failed. Status 403 means a person tried something they may not do.

## Failure behavior

| Failure | Result |
|---|---|
| Policy names an unknown class, role, purpose, or action | The gate does not start |
| Record cannot be written | The request fails, and nothing opens |
| Data platform fails | The request fails, and the failure is recorded |

## Speed

On one development computer with in-memory storage, a decision took under 0.01 ms and a full request about 0.3 ms at the median of 3,000 runs. This leaves out the network, a real data platform, and durable storage, so it is not a performance claim.
