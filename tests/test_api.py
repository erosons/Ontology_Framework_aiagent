import pytest
from fastapi.testclient import TestClient

from ontogate.api import create_app


@pytest.fixture
def client(world):
    return TestClient(create_app(world.gate, world.issuer.for_agent))


def head(token):
    return {"Authorization": f"Bearer {token}"}


def test_full_flow(client, world):
    task = client.post(
        "/tasks",
        headers=head(world.maria),
        json={"agent": "forecast-agent", "purpose": "load_forecast", "projects": ["forecasting"]},
    ).json()
    agent = head(task["agent_token"])
    body = {"resource": "demand_archive", "columns": ["megawatts"]}
    first = client.post("/requests", headers=agent, json=body).json()
    assert first["effect"] == "ask" and first["rows"] == []
    url = f"/approvals/{first['approval']}"
    assert client.post(url, headers=agent, json={"approve": True}).status_code == 401
    assert client.post(url, headers=head(world.sam), json={"approve": True}).status_code == 403
    assert client.post(url, headers=head(world.maria), json={"approve": True}).status_code == 204
    assert client.post("/requests", headers=agent, json=body).json()["rows"]


def test_identity_in_the_body_is_ignored(client, world):
    body = {"resource": "supply_contracts", "columns": ["price"], "person": "maria"}
    reply = client.post("/requests", headers=head(world.b_token), json=body).json()
    assert reply["code"] == "person_not_allowed"


def test_missing_token(client):
    assert client.post("/requests", json={"resource": "x", "columns": ["y"]}).status_code in (
        401,
        403,
    )
