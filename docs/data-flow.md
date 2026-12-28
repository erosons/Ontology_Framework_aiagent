# Data flow

## A request

```mermaid
sequenceDiagram
  autonumber
  actor P as Person
  participant A as AI agent
  participant G as Gateway
  participant E as Policy engine
  participant L as Linked record
  participant D as Data

  P->>G: Open task (agent, purpose, projects)
  G->>L: Record task_opened
  G-->>P: Task and agent token
  P->>A: Goal and agent token
  A->>G: Request columns
  G->>G: Verify token
  G->>E: Person, agent, task, data
  E-->>G: Allow, ask, or deny
  G->>L: Record the decision
  alt Allow
    G->>D: Read approved columns and rows
    D-->>G: Rows
    G->>G: Mask columns
    G->>L: Record the row count
    G-->>A: Rows
  else Ask
    G-->>A: Approval number, no data
  else Deny
    G-->>A: Reason, no data
  end
```

## An ask

```mermaid
sequenceDiagram
  autonumber
  actor P as Person
  participant A as AI agent
  participant G as Gateway
  participant L as Linked record

  A->>G: Request data outside the task
  G->>L: Record ask
  G-->>A: Approval number
  A-->>P: "I need this. May I?"
  P->>G: Approve or refuse, with the person's token
  G->>L: Record the answer
  A->>G: Same request again
  G->>G: Run every check again
  G-->>A: Rows, or the reason for refusal
```

Approval does not skip the other checks. If the agent was retired in the meantime, the second request is denied.

A production version should show the person the gate's own description of the request. An agent could describe it misleadingly.

## Meaning and rules

```mermaid
flowchart LR
  U[Unity Catalog OSS<br/>Turtle] --> O
  N[NVIDIA Auto Ontology<br/>Apache Ossie] --> O[Ontology]
  H[Hand-written Turtle] --> O
  O --> R{Human review}
  R --> E[Policy engine]
  C[Catalog] --> E
  P[Policy] --> E
  E --> V[Policy version<br/>saved in every decision]
  O --> T[Databricks tag statements<br/>for review]
```

In 0.1, a policy folder loads Turtle. Ossie files load through the Python adapter.

## Where sensitive data goes

| Place | Data values | Names of people, agents, and tables |
|---|---|---|
| AI agent | Approved rows, with masking | Yes |
| Gateway memory | During the request | Yes |
| Linked record | **No** | Yes |
| Anchor | No | No |
| Ontology, catalog, policy | No | Yes |

The record still shows who asked for what and when. Protect it, and set how long to keep it.
