# OntoGate: an ontology framework for governing AI agents

**OntoGate checks why an AI agent wants data, not only whether its user may open it.**

An agent often works through a person's account, so it can reach everything that person can. A normal permission check may pass even when the data has nothing to do with the task. OntoGate adds the missing question: *is this data needed for the purpose this person approved?*

It is a small, open reference implementation in Python, with an energy company as its example. It is an early prototype (0.1), not production software.

## How it works

```mermaid
flowchart LR
  P[Person] -->|opens a task with a purpose| G
  A[AI agent] -->|asks for data| G[OntoGate]
  O[(Ontology<br/>what data means)] --> G
  R[(Policy<br/>who, why, how)] --> G
  G -->|allow| D[(Data)]
  G -->|ask| P
  G -->|deny| X[Nothing opens]
  G -->|every decision| L[(Linked record)]
```

1. **Authentication:** a signed, short-lived token names the person, the agent, and the task.
2. **Authorization:** the person, agent, purpose, and task must all agree. The answer is allow, ask, or deny.
3. **Accounting:** each decision enters a linked record before any data opens.

## Try it

Python 3.11 or later is required.

```shell
git clone https://github.com/erosons/Ontology_Framework_aiagent
cd Ontology_Framework_aiagent
pip install -e ".[dev]"
ontogate demo
pytest
```

The demo uses invented data and no AI model. A shortened result:

| Request | Role check only | OntoGate |
|---|---|---|
| Forecast uses regional demand | allow | **allow** |
| Forecast opens meter readings | allow | **deny**: the purpose prohibits customer data |
| Forecast opens a supply contract | allow | **ask**: the purpose does not call for it |
| Forecast opens another project's demand data | allow | **ask**: outside the approved task |
| Billing opens an invoice | allow | **allow**, with the card reference masked |

No rule mentions meter readings. The ontology says they are personal usage, and personal usage is customer data.

## Where it fits

NVIDIA Auto Ontology and Databricks Unity Ontology help agents understand what data **means**. OntoGate uses that kind of meaning to decide what an agent may **do** with the data, and why. It is designed to work beside them.

| Project | What OntoGate does with it | Checked how |
|---|---|---|
| Unity Catalog OSS, `ontology` branch | Uses a Turtle ontology that its importer accepts | Its importer, with its test client |
| NVIDIA Auto Ontology | Reads the Apache Ossie files its converter writes | Its pinned converter |
| Apache Ossie | Reads and writes ontology documents | Its published schema and examples |
| Databricks SQL and tags | Read adapter and tag statements | Stand-in connection only, **not a live workspace** |

Details and versions are in [integrations](docs/integrations.md). This project is independent. NVIDIA, Databricks, and the Apache Software Foundation have not endorsed it, and it contains none of their code.

## Documents

| Document | What it covers |
|---|---|
| [Framework](docs/framework.md) | The idea, the ontology, AAA, and the seven layers |
| [High-level design](docs/HLD.md) | Parts, trust boundaries, and deployment |
| [Low-level design](docs/LLD.md) | Modules, data model, decision order, and interfaces |
| [Data flow](docs/data-flow.md) | How a request, an approval, and a record move |
| [Threat model](docs/threat-model.md) | What can go wrong and what remains open |
| [Integrations](docs/integrations.md) | NVIDIA, Databricks, and Apache Ossie |
| [Evaluation plan](docs/evaluation-plan.md) | Eleven experiments and the fair comparison |

## Limits

- The token issuer is a stand-in. Connect a real identity provider before real use.
- Only reading is supported. A policy that grants another action will not load.
- The record exposes tampering only if its anchor is stored where the record's administrators cannot change it.
- It has not been tested with a live AI agent, a live Databricks workspace, or a real company.
- It does not make an organization compliant with any law or standard.

## Contributing

Samson Eromonsei maintains this project. Changes go through a pull request; see [CONTRIBUTING](CONTRIBUTING.md). Parts of the code and documents were drafted with AI assistance.

## License

Apache License 2.0. See [LICENSE](LICENSE).
