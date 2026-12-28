import copy

import pytest
import yaml

from ontogate.ontology import DataClass, Ontology, OntologyError
from ontogate.policy import PolicyEngine, PolicyError


@pytest.fixture
def parts(energy):
    return (
        Ontology.from_turtle(energy / "ontology.ttl"),
        yaml.safe_load((energy / "policy.yaml").read_text()),
        yaml.safe_load((energy / "catalog.yaml").read_text()),
    )


@pytest.mark.parametrize(
    "change",
    [
        lambda p, c: p["purposes"]["load_forecast"].update(prohibits=["CustmerData"]),
        lambda p, c: p["purposes"]["load_forecast"].update(needs=[]),
        lambda p, c: p["people"]["maria"].update(roles=["boss"]),
        lambda p, c: p["agents"]["forecast-agent"].update(owner=""),
        lambda p, c: p["agents"]["forecast-agent"].update(purposes=["anything"]),
        lambda p, c: p["agents"]["forecast-agent"].update(actions=["read", "delete"]),
        lambda p, c: c["resources"]["invoices"]["columns"].update(email="Contact"),
    ],
)
def test_mistakes_stop_the_gate_from_starting(parts, change):
    ontology, policy, catalog = parts
    policy, catalog = copy.deepcopy(policy), copy.deepcopy(catalog)
    change(policy, catalog)
    with pytest.raises(PolicyError):
        PolicyEngine(ontology, policy, catalog)


def test_version_changes_with_the_rules(parts):
    ontology, policy, catalog = parts
    before = PolicyEngine(ontology, policy, catalog).version
    changed = copy.deepcopy(policy)
    changed["purposes"]["load_forecast"]["max_rows"] = 1
    assert PolicyEngine(ontology, policy, catalog).version == before
    assert PolicyEngine(ontology, changed, catalog).version != before


def test_cycle_and_unknown_parent_are_refused():
    with pytest.raises(OntologyError, match="cycle"):
        Ontology({"A": DataClass("A", parents={"B"}), "B": DataClass("B", parents={"A"})})
    with pytest.raises(OntologyError, match="unknown parent"):
        Ontology({"A": DataClass("A", parents={"Z"})})
