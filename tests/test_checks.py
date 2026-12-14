"""Every rule must find exactly the problems the generator planted: no misses, no false alarms."""

import pytest

from hubspot_audit.checks import REGISTRY

CHECK_IDS = [c.id for c in REGISTRY]


def test_every_check_has_planted_cases(planted):
    assert set(CHECK_IDS) <= set(planted), "each rule needs an answer key"


@pytest.mark.parametrize("check_id", CHECK_IDS)
def test_check_finds_exactly_the_planted_records(check_id, results, planted):
    found = {f.record_id for f in results[check_id].findings}
    assert found == set(planted[check_id])


@pytest.mark.parametrize("check_id,pairs", [("duplicate_contacts", "duplicate_contact_pairs"),
                                            ("duplicate_companies", "duplicate_company_pairs")])
def test_duplicates_keep_the_older_record(check_id, pairs, results, planted):
    findings = {f.record_id: f for f in results[check_id].findings}
    for keep, dup in planted[pairs]:
        assert findings[dup].related_ids == [keep]


def test_closed_deals_owned_by_departed_reps_are_not_flagged(portal, results):
    flagged = {f.record_id for f in results["inactive_owner"].findings}
    closed_departed = [d.id for d in portal.deals.values()
                       if not portal.is_open(d) and not portal.owner_active(d.get("hubspot_owner_id"))
                       and d.get("hubspot_owner_id")]
    assert closed_departed, "fixtures should include closed deals owned by departed reps"
    assert not flagged & set(closed_departed)


def test_populations_are_sensible(portal, results):
    assert results["duplicate_contacts"].population == len(portal.contacts)
    open_deals = sum(portal.is_open(d) for d in portal.deals.values())
    assert results["stale_open_deal"].population == open_deals
    assert results["inactive_owner"].population == len(portal.contacts) + len(portal.companies) + open_deals
    for r in results.values():
        assert 0 <= r.failed <= r.population
