# Integrations

Checked on December 27, 2026. These projects change quickly, so repeat the checks after an upgrade.

## Meaning compared with permission

| | NVIDIA Auto Ontology | Databricks Unity Ontology (open branch) | OntoGate |
|---|---|---|---|
| Main job | Reviewed business terms for writing SQL | Shared business context for agents and people | Allow, ask, or deny by purpose |
| Access checks | Uses the signed-in user's permissions | Filters by the caller's permissions | Adds agent, purpose, and task |
| Purpose of a request | Not found in the material reviewed | Not found in the material reviewed | Core feature |
| License | Apache 2.0 | Apache 2.0 | Apache 2.0 |

"Not found" means it did not appear in the documents and code reviewed. It does not prove the feature is absent. Databricks also offers attribute-based rules, and policies for agents through Unity Gateway, in its commercial platform. A fair test must turn those on.

## Databricks Unity Ontology

Source: [`unitycatalog/unitycatalog`](https://github.com/unitycatalog/unitycatalog), branch `ontology`, commit `b71d00c`.

- `examples/energy/ontology.ttl` uses the importer's vocabulary. Its importer planned and created all **10 classes** with no failures, using the project's own test client. That client has no tables, so it reported five unmatched table links.
- `Ontology.from_turtle` loaded the class page in the project's typed-page test file.
- **Not tested:** a running Unity Catalog server or a Databricks workspace.

With a server running:

```shell
uc-knowledge-import-rdf --file examples/energy/ontology.ttl --domain energy --dry-run
```

`ontogate databricks-tags` prints statements that copy each class to a Unity Catalog tag. Review them before running. `DatabricksBackend` reads through a connection you supply, and was tested only with a stand-in.

## NVIDIA Auto Ontology

Source: [`NVIDIA/Auto-Ontology`](https://github.com/NVIDIA/Auto-Ontology), commit `70e75e5`.

Auto Ontology exports Apache Ossie files. The test fixture was made by passing an invented energy model through the exact converter version that Auto Ontology pins. OntoGate loads the classes and table links from it. That converter writes an earlier layout of the format, so the adapter accepts both layouts.

```python
from ontogate.adapters import ossie

ontology = ossie.load("ontology.yaml", "semantic_model.yaml", "mapping.yaml")
```

The converted model had no parent classes. Add them in review, because they let one rule cover many tables.

**Not tested:** a running Auto Ontology service.

## Apache Ossie

Source: [`apache/ossie`](https://github.com/apache/ossie), commit `f04ba81`, specification `0.3.0.dev0`.

- The exported ontology passes the published JSON schema.
- Three official examples load, with their table links.

```shell
git clone https://github.com/apache/ossie
OSSIE_DIR=./ossie pytest tests/test_adapters.py
```

## NVIDIA OpenShell

[OpenShell](https://github.com/NVIDIA/OpenShell) limits an agent's files, processes, and network. It could enforce the boundary OntoGate depends on, by letting the agent reach the gate and nothing else. This is a design idea and has not been built.
