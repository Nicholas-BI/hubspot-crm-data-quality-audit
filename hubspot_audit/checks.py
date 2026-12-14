"""The audit rules.

Each check gets the loaded portal, the config and the as-of date, and returns
the size of the population it looked at plus one Finding per record that
fails. Checks only read; nothing here writes to HubSpot.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .client import Portal, Record
from .config import LIFECYCLE_ORDER
from .normalize import (blank, company_name_key, days_between, domain_key,
                        email_domain, parse_ts, person_key, valid_email)


@dataclass
class Finding:
    object_type: str
    record_id: str
    label: str
    detail: str
    related_ids: list = field(default_factory=list)


@dataclass
class Check:
    id: str
    title: str
    category: str
    severity: str
    why: str
    fix: str
    func: object = None


@dataclass
class CheckResult:
    check: Check
    population: int
    findings: list

    @property
    def failed(self) -> int:
        return len(self.findings)


REGISTRY: list[Check] = []


def check(id, title, category, severity, why, fix):
    def wrap(func):
        REGISTRY.append(Check(id, title, category, severity, why, fix, func))
        return func
    return wrap


# ---------------------------------------------------------------- labels

def contact_label(c: Record) -> str:
    name = f"{c.get('firstname') or ''} {c.get('lastname') or ''}".strip()
    return name or c.get("email") or f"Contact {c.id}"


def company_label(c: Record) -> str:
    return c.get("name") or c.get("domain") or f"Company {c.id}"


def deal_label(d: Record) -> str:
    return d.get("dealname") or f"Deal {d.id}"


LABELS = {"contacts": contact_label, "companies": company_label, "deals": deal_label}


def _older_first(records: list[Record]) -> list[Record]:
    def key(r: Record):
        ts = parse_ts(r.get("createdate"))
        return (ts.timestamp() if ts else float("inf"), int(r.id) if r.id.isdigit() else r.id)
    return sorted(records, key=key)


def _groups(records: dict, keyfuncs) -> list[list[Record]]:
    """Union records that share any non-empty key. Returns groups of 2+."""
    parent = {rid: rid for rid in records}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for keyfunc in keyfuncs:
        seen: dict = {}
        for rid, rec in records.items():
            k = keyfunc(rec)
            if k is None:
                continue
            if k in seen:
                parent[find(rid)] = find(seen[k])
            else:
                seen[k] = rid
    groups: dict = {}
    for rid in records:
        groups.setdefault(find(rid), []).append(records[rid])
    return [g for g in groups.values() if len(g) > 1]


def _duplicate_findings(object_type: str, groups: list[list[Record]], portal: Portal) -> list[Finding]:
    out = []
    label = LABELS[object_type]
    for group in groups:
        keep, *extras = _older_first(group)
        for extra in extras:
            out.append(Finding(object_type, extra.id, label(extra),
                               f"Likely duplicate of {label(keep)} (record {keep.id}); keep the older record",
                               [keep.id]))
    return out


# ---------------------------------------------------------------- uniqueness

FREEMAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "aol.com", "icloud.com", "live.com", "msn.com"}


@check("duplicate_contacts", "Duplicate contacts", "Uniqueness", "medium",
       "HubSpot already blocks two contacts with the same email, so the duplicates that get through have "
       "different emails: same person at the same company, or same name at the same email domain.",
       "Merge each pair from the record page (Actions, then Merge), keeping the older record so its "
       "history and form submissions stay on the primary.")
def duplicate_contacts(portal: Portal, cfg, as_of):
    def by_company(c):
        name = person_key(c.get("firstname"), c.get("lastname"))
        cos = c.linked("companies")
        return (name, cos[0]) if name and cos else None

    def by_domain(c):
        name = person_key(c.get("firstname"), c.get("lastname"))
        dom = email_domain(c.get("email"))
        return (name, dom) if name and dom and dom not in FREEMAIL else None

    groups = _groups(portal.contacts, [by_company, by_domain])
    return len(portal.contacts), _duplicate_findings("contacts", groups, portal)


@check("duplicate_companies", "Duplicate companies", "Uniqueness", "high",
       "Two records for one account split its contacts, deals and revenue between them, so neither "
       "record tells the whole story. Matched on the cleaned domain (www and http stripped) or the "
       "cleaned name (Inc, LLC and punctuation stripped).",
       "Merge, keeping the record with more deals and contacts. Make domain required when a company is "
       "created, since HubSpot only de-duplicates companies by domain.")
def duplicate_companies(portal: Portal, cfg, as_of):
    groups = _groups(portal.companies, [lambda c: domain_key(c.get("domain")),
                                        lambda c: company_name_key(c.get("name"))])
    return len(portal.companies), _duplicate_findings("companies", groups, portal)


# ---------------------------------------------------------------- completeness

def _missing(object_type: str, portal: Portal, cfg):
    records = getattr(portal, object_type)
    required = cfg["required_properties"].get(object_type, [])
    out = []
    for rec in records.values():
        missing = [p for p in required if blank(rec.get(p))]
        if missing:
            out.append(Finding(object_type, rec.id, LABELS[object_type](rec), "Missing " + ", ".join(missing)))
    return len(records), out


@check("contact_missing_required", "Contacts missing required properties", "Completeness", "medium",
       "Segments, lists and lifecycle reporting quietly skip records with blank key fields.",
       "Make these properties required when contacts are created, then backfill the gaps with an "
       "import update or a workflow.")
def contact_missing_required(portal, cfg, as_of):
    return _missing("contacts", portal, cfg)


@check("company_missing_required", "Companies missing required properties", "Completeness", "medium",
       "Without a domain, HubSpot can't de-duplicate or auto-associate contacts; without an industry, "
       "the account can't be segmented.",
       "Require domain and industry on company creation and backfill from your ERP or an enrichment tool.")
def company_missing_required(portal, cfg, as_of):
    return _missing("companies", portal, cfg)


@check("deal_missing_required", "Deals missing required properties", "Completeness", "high",
       "A deal with no amount or close date drops out of the forecast and pipeline reports.",
       "Use the pipeline's stage property requirements so amount and close date must be filled before a "
       "deal can move forward.")
def deal_missing_required(portal, cfg, as_of):
    return _missing("deals", portal, cfg)


# ---------------------------------------------------------------- validity

@check("invalid_email", "Malformed email addresses", "Validity", "medium",
       "These can't receive email and count against sending reputation when a send is attempted.",
       "Correct the address from the source (signature, ERP, the rep) or clear it.")
def invalid_email(portal, cfg, as_of):
    pop = [c for c in portal.contacts.values() if not blank(c.get("email"))]
    out = [Finding("contacts", c.id, contact_label(c), f"Email '{c.get('email')}' is not a valid address")
           for c in pop if not valid_email(c.get("email"))]
    return len(pop), out


@check("deal_invalid_stage", "Deals in a stage outside their pipeline", "Validity", "high",
       "The deal doesn't show on the pipeline board and is counted in no stage. This usually comes from "
       "an import or integration that set the stage without the pipeline.",
       "Move each deal to the right stage of its pipeline, and fix the import map or integration that "
       "writes dealstage.")
def deal_invalid_stage(portal, cfg, as_of):
    out = []
    for d in portal.deals.values():
        if blank(d.get("dealstage")):
            continue  # covered by deal_missing_required
        if portal.stage(d) is None:
            pipe = portal.pipelines.get(d.get("pipeline") or "")
            where = f"pipeline '{pipe.label}'" if pipe else f"unknown pipeline '{d.get('pipeline')}'"
            out.append(Finding("deals", d.id, deal_label(d), f"Stage '{d.get('dealstage')}' is not in {where}"))
    return len(portal.deals), out


@check("won_deal_zero_amount", "Closed-won deals with a $0 amount", "Validity", "high",
       "Won revenue reports and quota attainment count these as nothing.",
       "Enter the amount that was won, from the order or invoice.")
def won_deal_zero_amount(portal, cfg, as_of):
    won = [d for d in portal.deals.values() if portal.is_won(d)]
    out = []
    for d in won:
        amt = d.get("amount")
        try:
            zero = not blank(amt) and float(amt) == 0
        except ValueError:
            zero = False
        if zero:
            out.append(Finding("deals", d.id, deal_label(d), "Closed won with amount 0"))
    return len(won), out


# ---------------------------------------------------------------- relationships

@check("deal_without_company", "Deals with no company", "Relationships", "high",
       "The deal won't roll up into the account's revenue or show on the company record.",
       "Associate each deal with the buying company.")
def deal_without_company(portal, cfg, as_of):
    out = [Finding("deals", d.id, deal_label(d), "No associated company")
           for d in portal.deals.values() if not d.linked("companies")]
    return len(portal.deals), out


@check("deal_without_contact", "Deals with no contact", "Relationships", "low",
       "Nobody on the buying side is attached, so emails and meetings don't log to the deal.",
       "Associate the buyer or decision maker.")
def deal_without_contact(portal, cfg, as_of):
    out = [Finding("deals", d.id, deal_label(d), "No associated contact")
           for d in portal.deals.values() if not d.linked("contacts")]
    return len(portal.deals), out


@check("contact_without_company", "Contacts with no company", "Relationships", "medium",
       "The contact doesn't appear on any account, so account owners can't see them.",
       "Associate by email domain; HubSpot can do this automatically for new contacts once company "
       "domains are clean.")
def contact_without_company(portal, cfg, as_of):
    out = [Finding("contacts", c.id, contact_label(c), "No associated company")
           for c in portal.contacts.values() if not c.linked("companies")]
    return len(portal.contacts), out


@check("company_without_contacts", "Companies with no contacts", "Relationships", "low",
       "An account with nobody to call. Often a leftover from an import or a merge.",
       "Add the right contacts, or archive the company if it isn't a real account.")
def company_without_contacts(portal, cfg, as_of):
    out = [Finding("companies", co.id, company_label(co), "No associated contacts")
           for co in portal.companies.values() if not portal.company_contacts.get(co.id)]
    return len(portal.companies), out


# ---------------------------------------------------------------- timeliness

def _open_deals(portal):
    return [d for d in portal.deals.values() if portal.is_open(d)]


@check("stale_open_deal", "Open deals with no recent activity", "Timeliness", "high",
       "Deals sitting untouched past their stage's limit are usually dead and overstate the pipeline.",
       "Ask the owner to log a next step or close the deal lost. A workflow can create a task when a deal "
       "goes quiet for too long.")
def stale_open_deal(portal, cfg, as_of):
    pop = _open_deals(portal)
    limits = cfg["stale_days_by_stage"]
    out = []
    for d in pop:
        last = parse_ts(d.get("notes_last_updated")) or parse_ts(d.get("createdate"))
        if last is None:
            continue
        limit = int(limits.get(d.get("dealstage"), cfg["stale_days_default"]))
        idle = days_between(last, as_of)
        if idle > limit:
            stage = portal.stage(d)
            out.append(Finding("deals", d.id, deal_label(d),
                               f"No activity for {idle} days in '{stage.label}' (limit {limit})"))
    return len(pop), out


@check("open_deal_past_close_date", "Open deals past their close date", "Timeliness", "high",
       "The forecast still counts them in a month that's already over.",
       "Have the owner set a real close date or close the deal.")
def open_deal_past_close_date(portal, cfg, as_of):
    pop = _open_deals(portal)
    out = []
    for d in pop:
        close = parse_ts(d.get("closedate"))
        if close and close.date() < as_of:
            out.append(Finding("deals", d.id, deal_label(d),
                               f"Close date {close.date().isoformat()} is {(as_of - close.date()).days} days ago"))
    return len(pop), out


# ---------------------------------------------------------------- ownership

def _no_owner(object_type, records, title):
    out = [Finding(object_type, r.id, LABELS[object_type](r), title)
           for r in records if blank(r.get("hubspot_owner_id"))]
    return len(records), out


@check("contact_no_owner", "Contacts with no owner", "Ownership", "medium",
       "Nobody gets the task, the notification or the follow-up.",
       "Assign owners in bulk from a filtered view, and use a rotation or territory workflow for new contacts.")
def contact_no_owner(portal, cfg, as_of):
    return _no_owner("contacts", list(portal.contacts.values()), "No contact owner")


@check("company_no_owner", "Companies with no owner", "Ownership", "high",
       "An unowned account has no one responsible for it and drops out of every rep's views.",
       "Assign an account owner; most teams set this from territory or the ERP sales rep.")
def company_no_owner(portal, cfg, as_of):
    return _no_owner("companies", list(portal.companies.values()), "No company owner")


@check("open_deal_no_owner", "Open deals with no owner", "Ownership", "high",
       "An open deal nobody owns won't be worked or forecast.",
       "Assign a deal owner, usually the company owner.")
def open_deal_no_owner(portal, cfg, as_of):
    return _no_owner("deals", _open_deals(portal), "No deal owner")


@check("inactive_owner", "Records owned by a deactivated user", "Ownership", "high",
       "When a rep leaves, their records keep pointing at them. Closed deals are left alone on purpose; "
       "that's history.",
       "Before deactivating a user, filter by owner and bulk-reassign their contacts, companies and open deals.")
def inactive_owner(portal, cfg, as_of):
    pop: list[tuple[str, Record]] = (
        [("contacts", r) for r in portal.contacts.values()]
        + [("companies", r) for r in portal.companies.values()]
        + [("deals", r) for r in _open_deals(portal)]
    )
    out = []
    for object_type, r in pop:
        oid = r.get("hubspot_owner_id")
        if blank(oid) or portal.owner_active(oid):
            continue
        owner = portal.owners.get(oid)
        who = f"{owner.name} (deactivated)" if owner else f"owner id {oid}, which no longer exists"
        out.append(Finding(object_type, r.id, LABELS[object_type](r), f"Owned by {who}"))
    return len(pop), out


@check("contact_company_owner_mismatch", "Contact owner differs from company owner", "Ownership", "low",
       "Two reps working the same account. Sometimes intended (overlay or partner roles), often not.",
       "Align the contact owner with the account owner, or document the exception.")
def contact_company_owner_mismatch(portal, cfg, as_of):
    pop, out = 0, []
    for c in portal.contacts.values():
        cos = c.linked("companies")
        if not cos or cos[0] not in portal.companies:
            continue
        co = portal.companies[cos[0]]
        a, b = c.get("hubspot_owner_id"), co.get("hubspot_owner_id")
        if not (portal.owner_active(a) and portal.owner_active(b)):
            continue  # missing and inactive owners are their own checks
        pop += 1
        if a != b:
            out.append(Finding("contacts", c.id, contact_label(c),
                               f"Owner {portal.owners[a].name}, but {company_label(co)} is owned by {portal.owners[b].name}",
                               [co.id]))
    return pop, out


# ---------------------------------------------------------------- lifecycle

def _rank(stage):
    return LIFECYCLE_ORDER.index(stage) if stage in LIFECYCLE_ORDER else None


CUSTOMERISH = {"customer", "evangelist"}


@check("won_deal_contact_not_customer", "Contacts on a won deal not marked Customer", "Lifecycle", "medium",
       "Customer counts, marketing suppression lists and nurture emails all key off lifecycle stage.",
       "Turn on lifecycle stage sync in the deal pipeline's settings so a won deal sets its contacts to Customer.")
def won_deal_contact_not_customer(portal, cfg, as_of):
    pop, out = 0, []
    for c in portal.contacts.values():
        won = [d for d in portal.contact_deals.get(c.id, []) if portal.is_won(portal.deals[d])]
        if not won:
            continue
        pop += 1
        if c.get("lifecyclestage") not in CUSTOMERISH:
            out.append(Finding("contacts", c.id, contact_label(c),
                               f"Lifecycle '{c.get('lifecyclestage') or 'blank'}' but on a won deal", won))
    return pop, out


@check("won_deal_company_not_customer", "Companies with a won deal not marked Customer", "Lifecycle", "medium",
       "The account shows up in prospect lists and customer counts are understated.",
       "Same fix as for contacts: lifecycle stage sync on deal close-won, then backfill these.")
def won_deal_company_not_customer(portal, cfg, as_of):
    pop, out = 0, []
    for co in portal.companies.values():
        won = [d for d in portal.company_deals.get(co.id, []) if portal.is_won(portal.deals[d])]
        if not won:
            continue
        pop += 1
        if co.get("lifecyclestage") not in CUSTOMERISH:
            out.append(Finding("companies", co.id, company_label(co),
                               f"Lifecycle '{co.get('lifecyclestage') or 'blank'}' but has a won deal", won))
    return pop, out


@check("customer_without_won_deal", "Customers with no won deal", "Lifecycle", "low",
       "Marked Customer by hand or by an old import, with no won deal on the contact or their company "
       "to back it up.",
       "Confirm against the ERP. If they really bought, add the won deal; if not, move them back.")
def customer_without_won_deal(portal, cfg, as_of):
    pop, out = 0, []
    for c in portal.contacts.values():
        if c.get("lifecyclestage") != "customer":
            continue
        pop += 1
        deals = list(portal.contact_deals.get(c.id, []))
        for co in c.linked("companies"):
            deals += portal.company_deals.get(co, [])
        if not any(portal.is_won(portal.deals[d]) for d in deals if d in portal.deals):
            out.append(Finding("contacts", c.id, contact_label(c), "Customer, but no won deal on the contact or company"))
    return pop, out


@check("contact_ahead_of_company", "Contacts further along than their company", "Lifecycle", "low",
       "A contact can't be further down the funnel than the account they belong to, so one of the two "
       "is wrong. Customer stages are left to the won-deal checks.",
       "Move the company forward if the contact is right; otherwise correct the contact.")
def contact_ahead_of_company(portal, cfg, as_of):
    pop, out = 0, []
    for c in portal.contacts.values():
        cos = c.linked("companies")
        stage = c.get("lifecyclestage")
        if not cos or cos[0] not in portal.companies or stage in CUSTOMERISH:
            continue
        co = portal.companies[cos[0]]
        rc, rco = _rank(stage), _rank(co.get("lifecyclestage"))
        if rc is None or rco is None:
            continue
        pop += 1
        if rc > rco:
            out.append(Finding("contacts", c.id, contact_label(c),
                               f"Contact is '{stage}', {company_label(co)} is '{co.get('lifecyclestage')}'", [co.id]))
    return pop, out


def run_checks(portal: Portal, cfg: dict, as_of: date, only: list[str] | None = None) -> list[CheckResult]:
    results = []
    for chk in REGISTRY:
        if only and chk.id not in only:
            continue
        population, findings = chk.func(portal, cfg, as_of)
        results.append(CheckResult(chk, population, findings))
    return results
