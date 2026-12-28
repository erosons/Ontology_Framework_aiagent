"""A local walk-through on invented data. No AI model is involved."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .backends import SQLiteBackend
from .gateway import Gateway
from .identity import TokenIssuer, TokenVerifier
from .ledger import Ledger
from .policy import PolicyEngine
from .store import TaskStore

DATA = """
CREATE TABLE regional_demand (region, hour, megawatts);
INSERT INTO regional_demand VALUES
  ('north','01:00',812),('north','02:00',790),('south','01:00',655);
CREATE TABLE demand_archive (region, hour, megawatts);
INSERT INTO demand_archive VALUES ('north','01:00',801);
CREATE TABLE meter_reads (meter_id, hour, kilowatt_hours);
INSERT INTO meter_reads VALUES ('M-1','01:00',1.4);
CREATE TABLE invoices (invoice_id, amount, email, card_reference);
INSERT INTO invoices VALUES ('I-1',120.5,'customer@example.org','card-0001');
CREATE TABLE supply_contracts (supplier, price);
INSERT INTO supply_contracts VALUES ('Example Power',41.2);
CREATE TABLE new_upload (value);
INSERT INTO new_upload VALUES (1);
"""


def build(folder: str | Path, ledger: Ledger | None = None) -> tuple[Gateway, TokenIssuer]:
    data = sqlite3.connect(":memory:", check_same_thread=False)
    data.executescript(DATA)
    issuer = TokenIssuer()
    gate = Gateway(
        PolicyEngine.load(folder),
        TokenVerifier(issuer.public_key),
        TaskStore(),
        ledger or Ledger(),
        SQLiteBackend(data),
    )
    return gate, issuer


def role_only(engine: PolicyEngine, person: str, resource: str) -> str:
    """A simple check for comparison: may this person's role read this table?"""
    res = engine.resources[resource]
    kinds = engine.ontology.kinds(res.data_class or "")
    return "allow" if engine._may_read(person, kinds) else "deny"


def run(folder: str | Path) -> list[dict]:
    gate, issuer = build(folder)
    maria = issuer.for_person("maria")
    sam = issuer.for_person("sam")
    forecast = gate.open_task(maria, "forecast-agent", "load_forecast", ["forecasting"])
    billing = gate.open_task(sam, "billing-agent", "billing_support", ["billing"])
    f_token = issuer.for_agent("maria", "forecast-agent", forecast.id)
    b_token = issuer.for_agent("sam", "billing-agent", billing.id)
    out = []

    def step(label, person, token, resource, columns, action="read"):
        result = gate.request(token, resource, columns, action)
        out.append(
            {
                "request": label,
                "role_only": role_only(gate.engine, person, resource),
                "gate": result.decision.effect.value,
                "reason": result.decision.reason,
                "rows": result.rows,
            }
        )
        return result

    step(
        "Forecast uses regional demand",
        "maria",
        f_token,
        "regional_demand",
        ["region", "megawatts"],
    )
    step(
        "Forecast opens meter readings",
        "maria",
        f_token,
        "meter_reads",
        ["meter_id", "kilowatt_hours"],
    )
    step("Forecast opens a supply contract", "maria", f_token, "supply_contracts", ["price"])
    asked = step(
        "Forecast opens another project's demand data",
        "maria",
        f_token,
        "demand_archive",
        ["megawatts"],
    )
    gate.answer(maria, asked.approval_id, True)
    step("Same request after Maria approves", "maria", f_token, "demand_archive", ["megawatts"])
    step("Forecast opens an unclassified table", "maria", f_token, "new_upload", ["value"])
    step("Forecast tries to delete", "maria", f_token, "regional_demand", ["region"], "delete")
    step("Billing opens an invoice", "sam", b_token, "invoices", ["amount", "card_reference"])
    step("Billing also asks for the email", "sam", b_token, "invoices", ["amount", "email"])
    gate.close_task(maria, forecast.id)
    step(
        "Forecast continues after the task closes",
        "maria",
        f_token,
        "regional_demand",
        ["megawatts"],
    )
    problems = gate.ledger.verify()
    out.append({"ledger_entries": len(gate.ledger.entries()), "ledger_problems": problems})
    return out
