import json
from datetime import date
from pathlib import Path

import pytest

from hubspot_audit.checks import run_checks
from hubspot_audit.client import HubSpotClient
from hubspot_audit.config import load_config
from hubspot_audit.transport import FixtureTransport

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
AS_OF = date.fromisoformat(json.loads((FIXTURES / "meta.json").read_text())["as_of"])


@pytest.fixture(scope="session")
def planted():
    return json.loads((FIXTURES / "planted_issues.json").read_text())


@pytest.fixture(scope="session")
def portal():
    return HubSpotClient(FixtureTransport(FIXTURES)).load_portal("mock")


@pytest.fixture(scope="session")
def results(portal):
    return {r.check.id: r for r in run_checks(portal, load_config(), AS_OF)}
