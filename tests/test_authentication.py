from datetime import timedelta

import jwt
import pytest

from ontogate.gateway import NotAllowed
from ontogate.identity import AuthenticationError, TokenIssuer


def ask(world, token):
    return world.gate.request(token, "regional_demand", ["megawatts"])


def test_expired_token_is_refused(world):
    token = world.issuer.for_agent(
        "maria", "forecast-agent", world.forecast.id, ttl=timedelta(seconds=-1)
    )
    with pytest.raises(AuthenticationError):
        ask(world, token)


def test_token_from_another_issuer_is_refused(world):
    token = TokenIssuer().for_agent("maria", "forecast-agent", world.forecast.id)
    with pytest.raises(AuthenticationError):
        ask(world, token)


def test_unsigned_token_is_refused(world):
    claims = jwt.decode(world.f_token, options={"verify_signature": False})
    with pytest.raises(AuthenticationError):
        ask(world, jwt.encode(claims, None, algorithm="none"))


def test_revoked_token_is_refused(world):
    claims = jwt.decode(world.f_token, options={"verify_signature": False})
    world.gate.verifier.revoke(claims["jti"])
    with pytest.raises(AuthenticationError):
        ask(world, world.f_token)


def test_person_token_cannot_act_as_an_agent(world):
    with pytest.raises(AuthenticationError):
        ask(world, world.maria)


def test_agent_token_cannot_open_a_task(world):
    with pytest.raises(AuthenticationError):
        world.gate.open_task(world.f_token, "forecast-agent", "load_forecast", ["legal"])


def test_failed_sign_in_is_recorded(world):
    with pytest.raises(AuthenticationError):
        ask(world, "nonsense")
    assert world.gate.ledger.entries(code="not_authenticated")


def test_retired_agent_cannot_get_a_task(world):
    with pytest.raises(NotAllowed):
        world.gate.open_task(world.maria, "old-forecast-agent", "load_forecast", ["forecasting"])


@pytest.mark.parametrize("person,agent", [("sam", "forecast-agent"), ("maria", "billing-agent")])
def test_task_is_bound_to_person_and_agent(world, person, agent):
    token = world.issuer.for_agent(person, agent, world.forecast.id)
    assert ask(world, token).decision.code == "task_mismatch"
