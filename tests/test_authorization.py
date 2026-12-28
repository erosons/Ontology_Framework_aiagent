from datetime import timedelta

import pytest

from ontogate.gateway import NotAllowed


@pytest.mark.parametrize(
    "resource,columns,effect,code",
    [
        ("regional_demand", ["megawatts"], "allow", "all_agree"),
        ("meter_reads", ["kilowatt_hours"], "deny", "purpose_prohibits"),
        ("supply_contracts", ["price"], "ask", "not_needed"),
        ("demand_archive", ["megawatts"], "ask", "outside_task"),
        ("new_upload", ["value"], "deny", "unclassified"),
        ("missing", ["x"], "deny", "unknown_resource"),
        ("regional_demand", ["megawatts", "nope"], "deny", "unknown_column"),
        ("regional_demand", ["megawatts; DROP TABLE x"], "deny", "unknown_column"),
        ("regional_demand", [], "deny", "unknown_column"),
    ],
)
def test_forecast_decisions(world, resource, columns, effect, code):
    result = world.gate.request(world.f_token, resource, columns)
    assert (result.decision.effect, result.decision.code) == (effect, code)
    assert bool(result.rows) == (effect == "allow")


def test_child_class_is_covered_by_a_rule_on_its_parent(world):
    """No rule names PersonalUsage. It is blocked because it is a kind of CustomerData."""
    engine = world.gate.engine
    assert "PersonalUsage" not in engine.purposes["load_forecast"]["prohibits"]
    result = world.gate.request(world.f_token, "meter_reads", ["meter_id"])
    assert result.decision.code == "purpose_prohibits"


def test_person_is_the_ceiling(world):
    """Sam cannot read legal data, so an agent acting for him cannot either."""
    result = world.gate.request(world.b_token, "supply_contracts", ["price"])
    assert result.decision.code == "person_not_allowed"


def test_unapproved_action_is_denied(world):
    result = world.gate.request(world.f_token, "regional_demand", ["megawatts"], "delete")
    assert result.decision.code == "action_not_allowed"


def test_sensitive_column_is_masked(world):
    rows = world.gate.request(world.b_token, "invoices", ["amount", "card_reference"]).rows
    assert rows == [{"amount": 120.5, "card_reference": "***"}]


def test_one_unneeded_column_holds_the_whole_request(world):
    result = world.gate.request(world.b_token, "invoices", ["amount", "email"])
    assert result.decision.code == "not_needed" and not result.rows


def test_approval_covers_only_the_exact_request(world):
    asked = world.gate.request(world.f_token, "demand_archive", ["megawatts"])
    world.gate.answer(world.maria, asked.approval_id, True)
    again = world.gate.request(world.f_token, "demand_archive", ["megawatts"])
    assert again.decision.effect == "allow" and again.rows
    wider = world.gate.request(world.f_token, "demand_archive", ["megawatts", "region"])
    assert wider.decision.effect == "ask"


def test_refusal_is_final_for_the_task(world):
    asked = world.gate.request(world.f_token, "demand_archive", ["megawatts"])
    world.gate.answer(world.maria, asked.approval_id, False)
    again = world.gate.request(world.f_token, "demand_archive", ["megawatts"])
    assert again.decision.code == "person_refused"
    with pytest.raises(NotAllowed):
        world.gate.answer(world.maria, asked.approval_id, True)


def test_another_person_cannot_approve(world):
    asked = world.gate.request(world.f_token, "demand_archive", ["megawatts"])
    with pytest.raises(NotAllowed):
        world.gate.answer(world.sam, asked.approval_id, True)


def test_approval_never_overrides_a_prohibition(world):
    decision = world.gate.engine.decide(
        person="maria",
        agent="forecast-agent",
        task=world.forecast,
        action="read",
        resource="meter_reads",
        columns=("meter_id",),
        approved=True,
    )
    assert decision.code == "purpose_prohibits"


def test_closing_the_task_ends_access(world):
    world.gate.close_task(world.maria, world.forecast.id)
    result = world.gate.request(world.f_token, "regional_demand", ["megawatts"])
    assert result.decision.code == "task_closed"


def test_retiring_an_agent_ends_access_at_once(world):
    world.gate.engine.agents["forecast-agent"]["status"] = "retired"
    result = world.gate.request(world.f_token, "regional_demand", ["megawatts"])
    assert result.decision.code == "inactive_agent"


def test_task_limits(world):
    for projects, ttl in (
        (["unknown"], timedelta(hours=1)),
        ([], timedelta(hours=1)),
        (["forecasting"], timedelta(days=9)),
    ):
        with pytest.raises(NotAllowed):
            world.gate.open_task(world.maria, "forecast-agent", "load_forecast", projects, ttl)


def test_row_limit(world):
    assert len(world.gate.request(world.f_token, "regional_demand", ["region"], limit=1).rows) == 1
    world.gate.engine.purposes["load_forecast"]["max_rows"] = 2
    assert len(world.gate.request(world.f_token, "regional_demand", ["region"]).rows) == 2
