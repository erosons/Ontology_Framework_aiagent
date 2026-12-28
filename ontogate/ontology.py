"""The meaning layer: data classes, their parents, and the tables they describe.

The ontology describes data. It never makes an access decision.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rdflib import OWL, RDF, RDFS, SKOS, Graph, Namespace, URIRef

UC = Namespace("https://unitycatalog.io/ns/knowledge#")


class OntologyError(ValueError):
    """The ontology cannot be used safely."""


def local_name(iri: object) -> str:
    text = str(iri)
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def class_name(iri: object, label: object | None) -> str:
    """Unity Catalog exports use random identifiers, so those classes take their label."""
    if str(iri).startswith("urn:unitycatalog:") and label:
        return "".join(w[:1].upper() + w[1:] for w in str(label).replace("-", " ").split())
    return local_name(iri)


@dataclass
class DataClass:
    name: str
    label: str = ""
    definition: str = ""
    parents: set[str] = field(default_factory=set)
    tables: set[str] = field(default_factory=set)


class Ontology:
    def __init__(self, classes: dict[str, DataClass]):
        self.classes = classes
        for item in classes.values():
            for parent in item.parents:
                if parent not in classes:
                    raise OntologyError(f"{item.name} has an unknown parent: {parent}")
        self._ancestors = {name: self._walk(name, ()) for name in classes}

    def _walk(self, name: str, path: tuple[str, ...]) -> frozenset[str]:
        if name in path:
            raise OntologyError(f"cycle in class hierarchy: {' -> '.join((*path, name))}")
        found = {name}
        for parent in self.classes[name].parents:
            found |= self._walk(parent, (*path, name))
        return frozenset(found)

    def kinds(self, name: str) -> frozenset[str]:
        """A class and everything it is a kind of. Unknown classes return an empty set."""
        return self._ancestors.get(name, frozenset())

    @classmethod
    def from_turtle(cls, path: str | Path) -> Ontology:
        """Load OWL classes from Turtle, including files exported from Unity Catalog OSS."""
        graph = Graph().parse(str(path), format="turtle")
        classes: dict[str, DataClass] = {}
        for node in graph.subjects(RDF.type, OWL.Class):
            if not isinstance(node, URIRef):
                continue
            name = class_name(node, graph.value(node, RDFS.label))
            if name in classes:
                raise OntologyError(f"two classes share the name {name}")
            tables = set()
            for table in graph.objects(node, UC.mapsTo):
                full = graph.value(table, UC.fullName) or graph.value(table, RDFS.label)
                if full:
                    tables.add(str(full))
            classes[name] = DataClass(
                name=name,
                label=str(graph.value(node, RDFS.label) or name),
                definition=str(graph.value(node, SKOS.definition) or ""),
                parents={
                    class_name(p, graph.value(p, RDFS.label))
                    for p in graph.objects(node, RDFS.subClassOf)
                    if isinstance(p, URIRef) and p != OWL.Thing
                },
                tables=tables,
            )
        if not classes:
            raise OntologyError("no OWL classes found")
        return cls(classes)
