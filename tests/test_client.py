import io
import json
import urllib.error

import pytest

from hubspot_audit.client import HubSpotClient
from hubspot_audit.transport import FixtureTransport, HubSpotError, LiveTransport

from .conftest import FIXTURES


def test_paging_returns_the_same_portal_at_any_page_size(portal):
    small = HubSpotClient(FixtureTransport(FIXTURES), page_size=7).load_portal("mock")
    assert small.api_calls > portal.api_calls
    for kind in ("contacts", "companies", "deals"):
        a, b = getattr(portal, kind), getattr(small, kind)
        assert a.keys() == b.keys()
        assert all(a[k].assoc == b[k].assoc and a[k].props == b[k].props for k in a)


def test_duplicate_association_rows_are_collapsed(portal):
    # The fixtures list each primary company link twice, as the API does.
    contact = next(c for c in portal.contacts.values() if c.linked("companies"))
    assert len(contact.linked("companies")) == len(set(contact.linked("companies")))


def test_pipelines_know_won_and_lost(portal):
    sales = portal.pipelines["default"]
    assert sales.stages["closedwon"].is_won and sales.stages["closedwon"].is_closed
    assert sales.stages["closedlost"].is_closed and not sales.stages["closedlost"].is_won
    assert not sales.stages["contractsent"].is_closed


def test_archived_owners_are_loaded(portal):
    assert sum(o.archived for o in portal.owners.values()) == 2


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(code, headers=None, body=b"{}"):
    return urllib.error.HTTPError("https://api.hubapi.com/x", code, "err", headers or {}, io.BytesIO(body))


def test_live_transport_sends_bearer_token_and_retries_429():
    seen, waits = [], []
    replies = [http_error(429, {"Retry-After": "2"}), FakeResponse(json.dumps({"results": []}).encode())]

    def opener(request, timeout):
        seen.append(request)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    t = LiveTransport("pat-test-token", opener=opener, sleep=waits.append)
    assert t.get("/crm/v3/objects/contacts", {"limit": 100}) == {"results": []}
    assert seen[0].get_header("Authorization") == "Bearer pat-test-token"
    assert seen[0].get_method() == "GET"
    assert waits == [2.0]


def test_live_transport_explains_auth_errors_without_leaking_the_token():
    def opener(request, timeout):
        raise http_error(401, body=json.dumps({"message": "Authentication credentials not found."}).encode())

    t = LiveTransport("pat-secret-123", opener=opener, sleep=lambda s: None)
    with pytest.raises(HubSpotError) as err:
        t.get("/crm/v3/owners")
    assert "read scopes" in str(err.value)
    assert "pat-secret-123" not in str(err.value) and "pat-secret-123" not in repr(t)


def test_live_transport_needs_a_token():
    with pytest.raises(HubSpotError):
        LiveTransport("")
