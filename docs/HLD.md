# High-level design

## Goals

- Decide each agent request by person, agent, purpose, and task.
- Keep the decision outside the AI model.
- Record every decision before data opens.
- Use open formats, so meaning can come from other tools.

**Not goals for 0.1:** changing or deleting data, checking the text of an agent's answers, controlling physical equipment, or replacing a company's identity system.

## System view

```mermaid
flowchart TB
  subgraph Untrusted["Not trusted to decide"]
    AG[AI agent]
  end
  subgraph People
    PE[Person]
    ST[Data and security owners]
  end
  subgraph Gate["OntoGate: trusted"]
    API[HTTP interface]
    PEP[Gateway<br/>enforces]
    IDV[Token verifier]
    PDP[Policy engine<br/>decides]
    TS[(Tasks and approvals)]
    LG[(Linked record)]
  end
  subgraph Meaning["Meaning and rules: reviewed files"]
    ON[Ontology]
    CA[Catalog]
    PO[Policy]
  end
  IDP[Identity provider]
  AN[(Separate anchor)]
  DB[(Data platform)]

  PE -->|opens tasks, answers asks| API
  AG -->|requests data| API
  IDP -->|signed tokens| PE
  IDP -->|signed tokens| AG
  API --> PEP
  PEP --> IDV
  PEP --> PDP
  PEP --> TS
  PEP --> LG
  LG -->|newest digest| AN
  ST -->|review and approve| Meaning
  Meaning -->|loaded and checked at start| PDP
  PEP -->|only approved columns and rows| DB
```

## Parts

| Part | Responsibility | Must never |
|---|---|---|
| Gateway | Carries out each step in order | Open data before the decision is recorded |
| Token verifier | Proves the person, agent, and task | Trust identity sent in the body of a request |
| Policy engine | Returns allow, ask, or deny | Read data or change state |
| Task store | Holds tasks and answers to asks | Accept an answer from an agent |
| Linked record | Stores decisions and results | Store data values |
| Backend | Reads approved columns | Accept SQL from an agent |

## Trust boundaries

1. **Agent to gate.** The agent is treated as possibly misled. It holds a short-lived token and no database credentials.
2. **Gate to data.** Only the gate can connect. If an agent has another route to the data, the gate protects nothing.
3. **Record to anchor.** The anchor belongs in a system with different administrators.
4. **Files to gate.** Whoever changes the ontology or policy changes the rules. Protect both with review.

## Main choices

| Choice | Reason | Cost |
|---|---|---|
| Separate meaning from rules | An imported ontology cannot grant access | Two files must stay aligned. A check at start finds unknown names |
| Structured requests, not SQL | Columns can be checked exactly, and no SQL can be injected | No joins or free-form queries in 0.1 |
| Deny anything unclassified | A missing label is not treated as safe | New data waits for classification |
| Prohibitions beat approvals | A hurried approval cannot open prohibited data | A true exception needs a policy change |
| Record first, then open | A failure to record stops access | The record must be available |
| Ask as a third answer | People keep control of unusual needs | Too many asks lead to careless approval, so measure them |

## Deployment

```mermaid
flowchart LR
  subgraph AgentZone["Agent network"]
    A[Agent]
  end
  subgraph GateZone["Gate network"]
    G[OntoGate]
    S[(Tasks and record)]
  end
  subgraph DataZone["Data network"]
    D[(Databricks or other platform)]
  end
  subgraph AuditZone["Audit account"]
    N[(Anchor)]
  end
  A -->|HTTPS| G
  G --> S
  G --> D
  G -->|append only| N
  A -.-x|blocked| D
```

This is the target design. Version 0.1 runs on one computer, with SQLite and a demonstration token issuer.
