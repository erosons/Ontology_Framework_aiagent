import json
import os
import re
from pathlib import Path

import pytest
import yaml

from ontogate.adapters import databricks, ossie
from ontogate.backends import DatabricksBackend
from ontogate.ontology import Ontology
from ontogate.policy import PolicyEngine


def test_ossie_round_trip_keeps_the_hierarchy(energy, tmp_path):
    source = Ontology.from_turtle(energy / "ontology.ttl")
    path = tmp_path / "ontology.yaml"
    path.write_text(ossie.dump(source, "energy"))
    loaded = ossie.load(path)
    assert {n: loaded.kinds(n) for n in loaded.classes} == {
        n: source.kinds(n) for n in source.classes
    }


def test_ossie_mapping_links_concepts_to_tables(tmp_path):
    (tmp_path / "o.yaml").write_text(
        yaml.safe_dump({"concepts": [{"name": "Meter", "type": "EntityType", "extends": ["Any"]}]})
    )
    (tmp_path / "s.yaml").write_text(
        yaml.safe_dump({"datasets": [{"name": "METERS", "source": "energy.forecast.meter_reads"}]})
    )
    (tmp_path / "m.yaml").write_text(
        yaml.safe_dump(
            {
                "concept_mappings": [
                    {"concept": "Meter", "object_mappings": [{"expression": "METERS.METER_ID"}]}
                ]
            }
        )
    )
    loaded = ossie.load(tmp_path / "o.yaml", tmp_path / "s.yaml", tmp_path / "m.yaml")
    assert loaded.classes["Meter"].tables == {"energy.forecast.meter_reads"}


def test_databricks_tags(energy):
    lines = databricks.tag_statements(PolicyEngine.load(energy))
    assert (
        "ALTER TABLE `energy`.`billing`.`invoices` ALTER COLUMN `card_reference` "
        "SET TAGS ('ontogate_class' = 'PaymentDetail');"
    ) in lines
    assert not [line for line in lines if "new_upload" in line]


def test_databricks_backend_quotes_names():
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql):
            self.sql = sql

        def fetchall(self):
            return [(1,)]

    cursor = Cursor()
    connection = type("C", (), {"cursor": lambda self: cursor})()
    backend = DatabricksBackend(connection)
    assert backend.read("a.b.c", ("x",), 5) == [{"x": 1}]
    assert cursor.sql == "SELECT `x` FROM `a`.`b`.`c` LIMIT 5"
    with pytest.raises(ValueError, match="unsafe"):
        backend.read("a.b.c`; DROP TABLE t", ("x",), 5)


OSSIE = os.environ.get("OSSIE_DIR")


@pytest.mark.skipif(not OSSIE, reason="set OSSIE_DIR to a copy of apache/ossie")
def test_export_passes_the_official_ossie_schema(energy):
    from jsonschema import Draft202012Validator

    text = (Path(OSSIE) / "ontology/ontology.json").read_text()
    schema = json.loads(re.sub(r'"\$ref": "https://raw[^"]*"', '"type": "object"', text))
    document = yaml.safe_load(ossie.dump(Ontology.from_turtle(energy / "ontology.ttl"), "energy"))
    Draft202012Validator(schema).validate(document)


@pytest.mark.skipif(not OSSIE, reason="set OSSIE_DIR to a copy of apache/ossie")
@pytest.mark.parametrize("name", ["people", "flights", "sap_business_partner"])
def test_official_ossie_examples_load(name):
    base = Path(OSSIE) / "examples"
    loaded = ossie.load(
        base / f"{name}.ontology.yaml",
        base / f"{name}.semantic_model.yaml",
        base / f"{name}.mapping.yaml",
    )
    assert loaded.classes and any(c.tables for c in loaded.classes.values())


def test_output_of_the_nvidia_converter_loads():
    """Fixture made by passing an invented energy model through NVIDIA's Ossie converter."""
    base = Path(__file__).parent / "fixtures" / "auto_ontology"
    loaded = ossie.load(base / "ontology.yaml", base / "semantic_model.yaml", base / "mapping.yaml")
    assert {n: c.tables for n, c in loaded.classes.items()} == {
        "RegionalDemand": {"energy.forecast.regional_demand"},
        "MeterReads": {"energy.forecast.meter_reads"},
    }
