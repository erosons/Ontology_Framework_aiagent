# The framework

## The problem: permission is not purpose

A manager may read demand data, customer records, and contracts. She asks an agent for a demand forecast. The agent works through her access, so a normal check lets it read all three. The log shows a valid user with valid access. Nothing shows that two of the three had no part in the task.

Three ideas close the gap:

- An **ontology** says what the data is.
- A **policy** says which purposes need or prohibit it.
- A **gate** outside the AI model checks every request and records the answer.

## What the ontology contributes

An ontology describes kinds of things and how they relate:

> A meter reading is a kind of personal usage. Personal usage is a kind of customer data.

A rule about customer data then covers meter readings, and any table later classified the same way. The ontology **describes**. It never grants access and never blocks anything. The gate does that.

| Group | Examples | Where it lives in this project |
|---|---|---|
| Data | Aggregate demand, meter reading, contract | `ontology.ttl`, `catalog.yaml` |
| Identity | Person, role, agent, owner | `policy.yaml`, token |
| Purpose | Load forecast, billing support | `policy.yaml` |
| Task | One approved piece of work, with projects and an end time | Task store |
| Action | Read | `policy.yaml` |
| Rule | Need, prohibition, mask, row limit | `policy.yaml` |
| Evidence | Decision, reason, policy version, time | Linked record |

Purposes and rules stay out of the ontology file on purpose. Business experts can maintain meaning, while security owners approve rules. Importing an ontology can never grant access by itself, although a changed class can change which rules apply. Review both.

## Authentication, authorization, and accounting (AAA)

| Step | Question | What the gate checks |
|---|---|---|
| Authentication | Which person asked, and which agent acts? | Signature, expiry, revocation, and the kind of token |
| Authorization | Is this allowed on this data, for this purpose, in this task? | The fixed order in the [low-level design](LLD.md#decision-order) |
| Accounting | What was asked, decided, and opened? | Entries linked by digest and compared with a separate anchor |

The **account** is the identity being checked. **Accounting** is the record of what it did.

Two rules keep the steps honest:

1. **The person is the ceiling.** An agent never gains access that its person lacks.
2. **An agent cannot approve its own purpose.** Only the person who opened the task can answer an ask.

## The seven layers

| Layer | Question | In this version |
|---|---|---|
| 1. Business | Is there a real need? | Purposes, each with the data it needs |
| 2. Capability | Who owns the agent, and is it current? | Agent register with owner, version, status, and review date |
| 3. Data and policy | What is the data, and what rule applies? | Ontology, catalog, and policy files |
| 4. Technology | How do systems connect? | SQLite, a Databricks adapter, and an HTTP interface |
| 5. Security and identity | Whose authority is used, and how does it end? | Signed tokens, task expiry, and revocation |
| 6. Operability | Can it be run and maintained? | Policy versions, checks at start, and row limits. Monitoring is future work |
| 7. Access audit | Can the company prove what happened? | Linked record with a separate anchor |

The ontology is the shared language across the layers, not an eighth layer.

## Related work

Ontology-based policy is an established idea, and others are applying it to AI agents. Two 2026 examples are [AgenticRei](https://arxiv.org/abs/2612.04095) and [Deontic Policies for Runtime Governance](https://arxiv.org/abs/2606.19464). [Ostrog](https://github.com/sanyaden/ostrog) adds attribute-based rules to Unity Catalog OSS. This project makes no claim to be first. Its focus is purpose and task limits, an energy example, and tests that others can repeat.
