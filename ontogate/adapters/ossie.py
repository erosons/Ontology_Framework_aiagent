"""Apache Ossie ontology documents, the exchange format NVIDIA Auto Ontology exports.

Only class names, descriptions, parents, and simple table mappings are read. Ossie
documents carry meaning, not permission, so nothing here can grant access.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from ..ontology import DataClass, Ontology, OntologyError

VERSION = "0.3.0.dev0"
BUILT_IN = {"Any", "Boolean", "Date", "DateTime", "Decimal", "Float", "Integer", "String"}
DATASET = re.compile(r"\s*([A-Za-z_][\w]*)\.")


def _read(path: str | Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise OntologyError(f"{path} is not an Ossie document")
    return data


def _expressions(node: object):
    if isinstance(node, dict):
        if isinstance(node.get("expression"), str):
            yield node["expression"]
        for value in node.values():
            yield from _expressions(value)
    elif isinstance(node, list):
        for value in node:
            yield from _expressions(value)


def load(
    ontology: str | Path,
    semantic_model: str | Path | None = None,
    mapping: str | Path | None = None,
) -> Ontology:
    document = _read(ontology)
    # The current draft uses `concepts` and `name`. The converter pinned by NVIDIA Auto
    # Ontology in December 2026 still writes the earlier `ontology` and `concept`.
    concepts = [
        {**c, "name": c.get("name") or c.get("concept")}
        for c in document.get("concepts") or document.get("ontology") or []
    ]
    if not concepts:
        raise OntologyError("the Ossie ontology has no concepts")
    classes = {
        c["name"]: DataClass(
            name=c["name"],
            label=c["name"],
            definition=c.get("description", "").strip(),
            parents=set(c.get("extends") or ()) - BUILT_IN,
        )
        for c in concepts
    }
    if semantic_model and mapping:
        model = _read(semantic_model)
        models = model.get("semantic_model") or [model]  # the earlier draft wraps models in a list
        sources = {d["name"]: d["source"] for m in models for d in m.get("datasets", [])}
        for item in _read(mapping).get("concept_mappings", []):
            for text in _expressions(item.get("object_mappings", [])):
                found = DATASET.match(text)
                if found and found[1] in sources and item["concept"] in classes:
                    classes[item["concept"]].tables.add(sources[found[1]])
    return Ontology(classes)


def dump(ontology: Ontology, name: str) -> str:
    """Write an Ossie ontology document. Policy is left out on purpose."""
    concepts = []
    for item in sorted(ontology.classes.values(), key=lambda c: c.name):
        concept: dict = {"name": item.name, "type": "EntityType"}
        if item.definition:
            concept["description"] = item.definition
        concept["extends"] = sorted(item.parents) or ["Any"]
        concepts.append(concept)
    document = {"version": VERSION, "name": name, "concepts": concepts}
    return yaml.safe_dump(document, sort_keys=False, allow_unicode=True)
