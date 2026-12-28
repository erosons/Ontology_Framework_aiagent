from pathlib import Path

import pytest

from ontogate.demo import build

ENERGY = Path(__file__).parent.parent / "examples" / "energy"


class World:
    """A gate with one open forecasting task and one open billing task."""

    def __init__(self):
        self.gate, self.issuer = build(ENERGY)
        self.maria, self.sam = self.issuer.for_person("maria"), self.issuer.for_person("sam")
        self.forecast = self.gate.open_task(
            self.maria, "forecast-agent", "load_forecast", ["forecasting"]
        )
        self.billing = self.gate.open_task(
            self.sam, "billing-agent", "billing_support", ["billing"]
        )
        self.f_token = self.issuer.for_agent("maria", "forecast-agent", self.forecast.id)
        self.b_token = self.issuer.for_agent("sam", "billing-agent", self.billing.id)


@pytest.fixture
def world():
    return World()


@pytest.fixture
def energy():
    return ENERGY
