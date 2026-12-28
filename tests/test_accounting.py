import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from ontogate.demo import build
from ontogate.ledger import FileAnchor, Ledger


@pytest.fixture
def ledger(tmp_path):
    book = Ledger(str(tmp_path / "ledger.db"), FileAnchor(tmp_path / "head.anchor"))
    for number in range(5):
        book.append({"event": "test", "number": number})
    assert book.verify() == []
    return book


def test_edit_is_detected(ledger):
    ledger._db.execute("UPDATE ledger SET body=replace(body,'\"number\":2','\"number\":9') "
                       "WHERE seq=3")
    assert ledger.verify() == ["entry 3 was changed"]


def test_deletion_in_the_middle_is_detected(ledger):
    ledger._db.execute("DELETE FROM ledger WHERE seq=3")
    assert "entry 3 is missing" in ledger.verify()


def test_reordering_is_detected(ledger):
    ledger._db.executescript("UPDATE ledger SET seq=99 WHERE seq=2;"
                             "UPDATE ledger SET seq=2 WHERE seq=3;UPDATE ledger SET seq=3 "
                             "WHERE seq=99;")
    assert ledger.verify()


def test_cut_off_ending_is_detected(ledger):
    ledger._db.execute("DELETE FROM ledger WHERE seq=5")
    assert ledger.verify() == ["the record does not match its separate anchor"]


def test_full_rewrite_is_detected_by_the_anchor(ledger):
    """An administrator who recomputes every digest still cannot match the anchor."""
    previous = "0" * 64
    for seq in range(1, 6):
        body = json.dumps({"number": "forged"})
        digest = Ledger.digest(seq, previous, body)
        ledger._db.execute("UPDATE ledger SET body=?, previous=?, digest=? WHERE seq=?",
                           (body, previous, digest, seq))
        previous = digest
    assert ledger.verify() == ["the record does not match its separate anchor"]


def test_parallel_writes_stay_linked(ledger):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: ledger.append({"number": n}), range(100)))
    assert ledger.verify() == [] and len(ledger.entries()) == 105


def test_no_data_opens_when_the_record_fails(energy):
    class Broken(Ledger):
        def append(self, entry):
            if entry.get("event") == "request":
                raise OSError("disk full")
            return super().append(entry)

    gate, issuer = build(energy, Broken())
    task = gate.open_task(issuer.for_person("maria"), "forecast-agent", "load_forecast",
                          ["forecasting"])
    opened = []
    gate._backend.read = lambda *a: opened.append(a)
    with pytest.raises(OSError, match="disk full"):
        gate.request(issuer.for_agent("maria", "forecast-agent", task.id), "regional_demand",
                     ["megawatts"])
    assert not opened


def test_record_answers_the_audit_questions(world):
    world.gate.request(world.f_token, "meter_reads", ["meter_id"])
    entry = world.gate.ledger.entries(event="request")[-1]
    expected = {"person": "maria", "agent": "forecast-agent", "task": world.forecast.id,
                "resource": "meter_reads", "effect": "deny", "code": "purpose_prohibits"}
    assert expected.items() <= entry.items()
    assert entry["policy"] == world.gate.engine.version and entry["time"]


def test_record_holds_no_data_values(world):
    world.gate.request(world.b_token, "invoices", ["amount", "card_reference"])
    assert "card-0001" not in json.dumps(world.gate.ledger.entries())
