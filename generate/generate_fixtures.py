"""Generate a fictional HubSpot portal as API-shaped JSON fixtures.

"Ashgrove Pump & Valve" is a made-up seller of industrial pumps and valves.
Every company, person, owner and amount below comes from a fixed random seed.
Company domains use the reserved .example top-level domain, so none of them
can belong to a real business.

The generator first builds a clean portal, then plants a known set of
problems and writes them to fixtures/planted_issues.json. The tests check
that every audit rule finds exactly the planted records.

    python generate/generate_fixtures.py
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SEED = 20261201
AS_OF = date(2026, 12, 1)
OUT = Path(__file__).resolve().parent.parent / "fixtures"
rng = random.Random(SEED)

FIRST = ["James", "Maria", "Robert", "Linda", "Michael", "Patricia", "David", "Jennifer", "William", "Elizabeth",
         "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Daniel", "Karen", "Matthew", "Nancy",
         "Anthony", "Lisa", "Mark", "Betty", "Steven", "Sandra", "Paul", "Ashley", "Andrew", "Heather",
         "Joshua", "Emily", "Kevin", "Donna", "Brian", "Michelle", "George", "Carol", "Ryan", "Amanda",
         "Jacob", "Melissa", "Gary", "Deborah", "Eric", "Monica", "Jonathan", "Rebecca", "Dennis", "Laura",
         "Justin", "Sharon", "Scott", "Cynthia", "Brandon", "Kathleen", "Raymond", "Amy", "Samuel", "Angela",
         "Priya", "Wei", "Carlos", "Fatima", "Dmitri", "Aisha", "Kenji", "Lucia", "Omar", "Ingrid"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
        "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
        "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
        "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
        "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts",
        "Kowalski", "Novak", "Okafor", "Patel", "Schmidt", "Lindqvist", "Morales", "Tanaka", "Byrne", "Fischer"]
CO_A = ["North", "Iron", "Blue", "Granite", "Summit", "Prairie", "Harbor", "Cedar", "Copper", "Silver",
        "Lake", "River", "Stone", "Eagle", "Pioneer", "Keystone", "Frontier", "Liberty", "Union", "Valley",
        "Bright", "Maple", "Oak", "Pine", "Clear", "Great", "High", "Red", "Twin", "Old"]
CO_B = ["field", "point", "brook", "ridge", "gate", "wood", "haven", "land", "mark", "stone", "view", "dale"]
CO_C = ["Processing", "Chemical", "Foods", "Water Works", "Energy", "Fabrication", "Plastics", "Dairy",
        "Brewing", "Paper Mill", "Utilities", "Refining", "Coatings", "Mining", "Treatment"]
SUFFIX = ["Inc.", "LLC", "Co.", "Corp.", "", "", ""]
INDUSTRY = {"Processing": "MECHANICAL_OR_INDUSTRIAL_ENGINEERING", "Chemical": "CHEMICALS", "Foods": "FOOD_PRODUCTION",
            "Water Works": "UTILITIES", "Energy": "OIL_ENERGY", "Fabrication": "MACHINERY", "Plastics": "CHEMICALS",
            "Dairy": "DAIRY", "Brewing": "FOOD_BEVERAGES", "Paper Mill": "PAPER_FOREST_PRODUCTS",
            "Utilities": "UTILITIES", "Refining": "OIL_ENERGY", "Coatings": "CHEMICALS", "Mining": "MINING_METALS",
            "Treatment": "ENVIRONMENTAL_SERVICES"}
CITIES = [("Toledo", "Ohio"), ("Akron", "Ohio"), ("Dayton", "Ohio"), ("Fort Wayne", "Indiana"),
          ("Grand Rapids", "Michigan"), ("Erie", "Pennsylvania"), ("Peoria", "Illinois"), ("Rockford", "Illinois"),
          ("Lansing", "Michigan"), ("Evansville", "Indiana"), ("Green Bay", "Wisconsin"), ("Lexington", "Kentucky"),
          ("Wheeling", "West Virginia"), ("Youngstown", "Ohio"), ("Madison", "Wisconsin"), ("Davenport", "Iowa")]
TITLES = ["Plant Manager", "Maintenance Manager", "Purchasing Manager", "Buyer", "Reliability Engineer",
          "Operations Director", "Process Engineer", "Maintenance Supervisor", "VP Operations", "Facilities Manager"]
PRODUCTS = ["Centrifugal pumps", "Diaphragm pumps", "Control valves", "Pump rebuild", "Valve retrofit",
            "Metering pumps", "Spare parts kit", "Seal upgrade", "Booster station"]

OWNERS = [("Dana", "Whitfield"), ("Marcus", "Bell"), ("Rosa", "Delgado"), ("Ken", "Albright"), ("Tasha", "Monroe"),
          ("Victor", "Hale"), ("Grace", "Lindgren"), ("Owen", "Pryor"), ("Nadia", "Farouk"), ("Reid", "Bramwell"),
          ("Hector", "Vance"), ("Ivy", "Castellan")]  # last two have left the company

SALES = "default"
SERVICE = "28431907"
PIPELINES = [
    {"id": SALES, "label": "Sales Pipeline", "displayOrder": 0, "archived": False, "stages": [
        {"id": "appointmentscheduled", "label": "Appointment Scheduled", "displayOrder": 0, "metadata": {"isClosed": "false", "probability": "0.2"}},
        {"id": "qualifiedtobuy", "label": "Qualified To Buy", "displayOrder": 1, "metadata": {"isClosed": "false", "probability": "0.4"}},
        {"id": "presentationscheduled", "label": "Presentation Scheduled", "displayOrder": 2, "metadata": {"isClosed": "false", "probability": "0.6"}},
        {"id": "decisionmakerboughtin", "label": "Decision Maker Bought-In", "displayOrder": 3, "metadata": {"isClosed": "false", "probability": "0.8"}},
        {"id": "contractsent", "label": "Contract Sent", "displayOrder": 4, "metadata": {"isClosed": "false", "probability": "0.9"}},
        {"id": "closedwon", "label": "Closed Won", "displayOrder": 5, "metadata": {"isClosed": "true", "probability": "1.0"}},
        {"id": "closedlost", "label": "Closed Lost", "displayOrder": 6, "metadata": {"isClosed": "true", "probability": "0.0"}},
    ]},
    {"id": SERVICE, "label": "Service Contracts", "displayOrder": 1, "archived": False, "stages": [
        {"id": "61770101", "label": "Renewal Identified", "displayOrder": 0, "metadata": {"isClosed": "false", "probability": "0.5"}},
        {"id": "61770102", "label": "Quote Sent", "displayOrder": 1, "metadata": {"isClosed": "false", "probability": "0.8"}},
        {"id": "61770103", "label": "Renewed", "displayOrder": 2, "metadata": {"isClosed": "true", "probability": "1.0"}},
        {"id": "61770104", "label": "Not Renewed", "displayOrder": 3, "metadata": {"isClosed": "true", "probability": "0.0"}},
    ]},
]
OPEN_STAGES = {SALES: ["appointmentscheduled", "qualifiedtobuy", "presentationscheduled", "decisionmakerboughtin", "contractsent"],
               SERVICE: ["61770101", "61770102"]}
WON = {SALES: "closedwon", SERVICE: "61770103"}
LOST = {SALES: "closedlost", SERVICE: "61770104"}
# Mirrors the default stale thresholds in hubspot_audit/config.py
STALE = {"appointmentscheduled": 30, "qualifiedtobuy": 30, "presentationscheduled": 21,
         "decisionmakerboughtin": 21, "contractsent": 14}
STALE_DEFAULT = 30
RANK = ["subscriber", "lead", "marketingqualifiedlead", "salesqualifiedlead", "opportunity", "customer"]


def ts(d: date | datetime) -> str:
    if isinstance(d, date) and not isinstance(d, datetime):
        d = datetime(d.year, d.month, d.day, rng.randint(13, 22), rng.randint(0, 59), rng.randint(0, 59), tzinfo=timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{rng.randint(0, 999):03d}Z"


def days_ago(n: int) -> date:
    return AS_OF - timedelta(days=n)


def slug(text: str) -> str:
    return "".join(ch for ch in text.lower().replace(" ", "-") if ch.isalnum() or ch == "-")


class Ids:
    def __init__(self, start):
        self.n = start

    def __call__(self):
        self.n += rng.randint(1, 9)
        return str(self.n)


contact_id, company_id, deal_id = Ids(40100), Ids(7_000_000), Ids(1_200_000)

# ------------------------------------------------------------------ owners
owners = []
for i, (fn, ln) in enumerate(OWNERS):
    owners.append({"id": str(81_234_500 + i * 17), "email": f"{fn.lower()}.{ln.lower()}@ashgrove-pv.example",
                   "firstName": fn, "lastName": ln, "userId": 5_120_000 + i, "createdAt": ts(days_ago(900 - i * 20)),
                   "updatedAt": ts(days_ago(40)), "archived": i >= 10, "teams": []})
ACTIVE = [o["id"] for o in owners if not o["archived"]]
ARCHIVED = [o["id"] for o in owners if o["archived"]]

# ------------------------------------------------------------------ companies
companies, used_names, used_domains = {}, set(), set()


def new_company_name():
    while True:
        kind = rng.choice(CO_C)
        base = rng.choice(CO_A) + rng.choice(CO_B)
        if base.lower() in used_names:
            continue
        used_names.add(base.lower())
        return base, kind


def make_company(base, kind, owner, created):
    suffix = rng.choice(SUFFIX)
    name = f"{base} {kind}" + (f" {suffix}" if suffix else "")
    domain = f"{slug(base + ' ' + kind)}.example"
    city, state = rng.choice(CITIES)
    cid = company_id()
    companies[cid] = {"id": cid, "properties": {
        "name": name, "domain": domain, "industry": INDUSTRY[kind], "city": city, "state": state,
        "country": "United States", "lifecyclestage": "lead", "hubspot_owner_id": owner,
        "createdate": ts(created), "hs_lastmodifieddate": ts(days_ago(rng.randint(1, 60))), "hs_object_id": cid,
    }, "createdAt": None, "updatedAt": None, "archived": False}
    used_domains.add(domain)
    return cid


for _ in range(200):
    base, kind = new_company_name()
    make_company(base, kind, rng.choice(ACTIVE), days_ago(rng.randint(120, 1000)))

# ------------------------------------------------------------------ contacts
contacts, name_keys = {}, set()
company_contacts: dict[str, list[str]] = {cid: [] for cid in companies}


def new_person(domain, company):
    while True:
        fn, ln = rng.choice(FIRST), rng.choice(LAST)
        k1, k2 = (fn + ln, company), (fn + ln, domain)
        if k1 not in name_keys and k2 not in name_keys:
            name_keys.update({k1, k2})
            return fn, ln


def make_contact(company, owner, created, email=None, person=None, domain=None):
    domain = domain or companies[company]["properties"]["domain"]
    fn, ln = person or new_person(domain, company)
    cid = contact_id()
    contacts[cid] = {"id": cid, "properties": {
        "email": email or f"{fn[0].lower()}{ln.lower()}@{domain}", "firstname": fn, "lastname": ln,
        "jobtitle": rng.choice(TITLES), "phone": f"+1 555 01{rng.randint(10, 99)} {rng.randint(1000, 9999)}",
        "lifecyclestage": "lead", "hubspot_owner_id": owner, "createdate": ts(created),
        "lastmodifieddate": ts(days_ago(rng.randint(1, 60))), "hs_object_id": cid,
    }, "createdAt": None, "updatedAt": None, "archived": False, "associations": {}}
    if company:
        contacts[cid]["associations"]["companies"] = {"results": [
            {"id": company, "type": "contact_to_company"},
            {"id": company, "type": "contact_to_company_unlabeled"},  # the API lists primary links twice
        ]}
        company_contacts.setdefault(company, []).append(cid)
    return cid


for co in list(companies):
    p = companies[co]["properties"]
    created = datetime.fromisoformat(p["createdate"].replace("Z", "+00:00")).date()
    for _ in range(rng.choice([1, 2, 2, 3, 3, 4])):
        make_contact(co, p["hubspot_owner_id"], created + timedelta(days=rng.randint(0, 60)))

# ------------------------------------------------------------------ deals
deals = {}


def make_deal(company, status):
    co = companies[company]["properties"]
    pipeline = SERVICE if rng.random() < 0.2 else SALES
    if status == "open":
        stage = rng.choice(OPEN_STAGES[pipeline])
        close = AS_OF + timedelta(days=rng.randint(7, 120))
        created = days_ago(rng.randint(20, 150))
        activity = days_ago(rng.randint(0, STALE.get(stage, STALE_DEFAULT) - 3))
    else:
        stage = WON[pipeline] if status == "won" else LOST[pipeline]
        close = days_ago(rng.randint(10, 700))
        created = close - timedelta(days=rng.randint(15, 120))
        activity = close + timedelta(days=rng.randint(0, 5))
    amount = round(rng.choice([2_500, 6_000, 12_000, 18_000, 35_000, 60_000]) * rng.uniform(0.6, 1.6), -2)
    did = deal_id()
    contacts_here = company_contacts[company]
    picked = rng.sample(contacts_here, k=min(len(contacts_here), rng.choice([1, 1, 2])))
    deals[did] = {"id": did, "properties": {
        "dealname": f"{co['name'].split(' ')[0]} - {rng.choice(PRODUCTS)}", "amount": f"{amount:.2f}",
        "dealstage": stage, "pipeline": pipeline, "closedate": ts(close), "hubspot_owner_id": co["hubspot_owner_id"],
        "createdate": ts(created), "hs_lastmodifieddate": ts(min(activity + timedelta(days=1), AS_OF)),
        "notes_last_updated": ts(activity), "hs_object_id": did,
    }, "createdAt": None, "updatedAt": None, "archived": False, "associations": {
        "companies": {"results": [{"id": company, "type": "deal_to_company"},
                                  {"id": company, "type": "deal_to_company_unlabeled"}]},
        "contacts": {"results": [{"id": c, "type": "deal_to_contact"} for c in picked]},
    }}
    return did


co_list = list(companies)
rng.shuffle(co_list)
for co in co_list[:150]:  # 50 companies stay deal-free prospects
    for _ in range(rng.choice([1, 1, 2, 2, 3])):
        make_deal(co, rng.choices(["won", "lost", "open"], weights=[45, 25, 30])[0])


def assoc(rec, kind):
    seen = []
    for row in rec.get("associations", {}).get(kind, {}).get("results", []):
        if row["id"] not in seen:
            seen.append(row["id"])
    return seen


def status(deal):
    st = deal["properties"]["dealstage"]
    return "won" if st in WON.values() else "lost" if st in LOST.values() else "open"


# ------------------------------------------------------------------ consistent lifecycle stages
contact_deals, company_deals = {}, {}
for did, d in deals.items():
    for c in assoc(d, "contacts"):
        contact_deals.setdefault(c, []).append(did)
    for co in assoc(d, "companies"):
        company_deals.setdefault(co, []).append(did)

for co, rec in companies.items():
    sts = {status(deals[d]) for d in company_deals.get(co, [])}
    rec["properties"]["lifecyclestage"] = "customer" if "won" in sts else "opportunity" if sts else "lead"
for cid, rec in contacts.items():
    sts = {status(deals[d]) for d in contact_deals.get(cid, [])}
    if "won" in sts:
        stage = "customer"
    elif sts:
        stage = "opportunity"
    else:
        co_stage = companies[assoc(rec, "companies")[0]]["properties"]["lifecyclestage"]
        stage = rng.choice(["subscriber", "lead"] if co_stage == "lead" else ["subscriber", "lead", "marketingqualifiedlead"])
    rec["properties"]["lifecyclestage"] = stage

# ------------------------------------------------------------------ plant problems
planted: dict[str, list] = {}
used: set[str] = set()


def pick(pool, n):
    pool = sorted(set(pool) - used, key=int)
    chosen = rng.sample(pool, n)
    used.update(chosen)
    return sorted(chosen, key=int)


def plant(key, ids):
    planted.setdefault(key, []).extend(ids)


dealless_contacts = [c for c in contacts if c not in contact_deals]
open_deals = [d for d in deals if status(deals[d]) == "open"]
won_deals = [d for d in deals if status(deals[d]) == "won"]
lost_deals = [d for d in deals if status(deals[d]) == "lost"]

# Duplicate contacts: same person, same company, different email.
dup_contacts = []
for keep in pick(dealless_contacts, 4):
    p = contacts[keep]["properties"]
    co = assoc(contacts[keep], "companies")[0]
    dom = companies[co]["properties"]["domain"]
    created = datetime.fromisoformat(p["createdate"].replace("Z", "+00:00")).date() + timedelta(days=rng.randint(30, 200))
    dup = make_contact(co, p["hubspot_owner_id"], min(created, days_ago(3)),
                       email=f"{p['firstname'].lower()}.{p['lastname'].lower()}@{dom}", person=(p["firstname"], p["lastname"]))
    contacts[dup]["properties"]["lifecyclestage"] = "lead" if p["lifecyclestage"] != "subscriber" else "subscriber"
    used.add(dup)
    dup_contacts.append([keep, dup])
# ...and two created from a form with no company link, same name and email domain.
orphan_dups = []
for keep in pick(dealless_contacts, 2):
    p = contacts[keep]["properties"]
    dom = p["email"].split("@")[1]
    dup = make_contact(None, p["hubspot_owner_id"], days_ago(rng.randint(5, 60)), domain=dom,
                       email=f"{p['firstname'].lower()}{p['lastname'][0].lower()}@{dom}", person=(p["firstname"], p["lastname"]))
    contacts[dup]["properties"]["lifecyclestage"] = "subscriber"
    used.add(dup)
    orphan_dups.append([keep, dup])
planted["duplicate_contacts"] = [pair[1] for pair in dup_contacts + orphan_dups]
planted["duplicate_contact_pairs"] = dup_contacts + orphan_dups

# Duplicate companies: same domain written differently, or same name with no domain.
dup_companies = []
SUFFIXES = (" Inc.", " LLC", " Co.", " Corp.")


def name_variant(name):
    for suf in SUFFIXES:
        if name.endswith(suf):
            return name[: -len(suf)]
    return name + " Inc."


for keep in pick([c for c in companies if c in company_deals], 3):
    p = companies[keep]["properties"]
    dup = make_company("Dup", "Processing", p["hubspot_owner_id"], days_ago(rng.randint(10, 90)))
    companies[dup]["properties"].update({
        "name": name_variant(p["name"]), "industry": p["industry"], "city": p["city"], "state": p["state"],
        "domain": rng.choice([f"www.{p['domain']}", f"https://{p['domain']}/", p["domain"].upper()])})
    make_contact(dup, p["hubspot_owner_id"], days_ago(rng.randint(2, 9)), domain=p["domain"])
    used.add(dup)
    dup_companies.append([keep, dup])
nodomain_dups = []
for keep in pick([c for c in companies if c not in company_deals], 2):
    p = companies[keep]["properties"]
    dup = make_company("Dup", "Processing", p["hubspot_owner_id"], days_ago(rng.randint(10, 90)))
    companies[dup]["properties"].update({"name": p["name"].upper().replace(".", ""), "domain": None,
                                         "industry": p["industry"], "city": p["city"], "state": p["state"]})
    make_contact(dup, p["hubspot_owner_id"], days_ago(rng.randint(2, 9)), domain=p["domain"])
    used.add(dup)
    nodomain_dups.append([keep, dup])
planted["duplicate_companies"] = [pair[1] for pair in dup_companies + nodomain_dups]
planted["duplicate_company_pairs"] = dup_companies + nodomain_dups

# Missing required properties.
c_missing_email = pick(dealless_contacts, 3)
c_missing_lc = pick(dealless_contacts, 4)
for c in c_missing_email:
    contacts[c]["properties"]["email"] = None
for c in c_missing_lc:
    contacts[c]["properties"]["lifecyclestage"] = None
plant("contact_missing_required", c_missing_email + c_missing_lc)

co_missing_industry = pick(companies, 5)
co_missing_domain = pick([c for c in companies if c not in company_deals], 2)
for c in co_missing_industry:
    companies[c]["properties"]["industry"] = None
for c in co_missing_domain:
    companies[c]["properties"]["domain"] = None
plant("company_missing_required", co_missing_industry + co_missing_domain + [p[1] for p in nodomain_dups])

d_missing_amount = pick(open_deals, 4)
d_missing_close = pick(open_deals, 2)
for d in d_missing_amount:
    deals[d]["properties"]["amount"] = None
for d in d_missing_close:
    deals[d]["properties"]["closedate"] = None
plant("deal_missing_required", d_missing_amount + d_missing_close)

# Validity.
bad_emails = ["{f}.{l}@{d}".replace("@{d}", "@{root}"), "{f}@@{d}", "{f} {l}@{d}", "n/a"]
c_bad_email = pick(dealless_contacts, 4)
for c, pattern in zip(c_bad_email, bad_emails):
    p = contacts[c]["properties"]
    dom = p["email"].split("@")[1]
    p["email"] = pattern.format(f=p["firstname"].lower(), l=p["lastname"].lower(), d=dom, root=dom.split(".")[0])
plant("invalid_email", c_bad_email)

d_bad_stage = pick(open_deals, 2)
for d in d_bad_stage:
    deals[d]["properties"].update({"pipeline": SERVICE, "dealstage": "presentationscheduled"})
plant("deal_invalid_stage", d_bad_stage)

d_zero = pick(won_deals, 3)
for d in d_zero:
    deals[d]["properties"]["amount"] = "0"
plant("won_deal_zero_amount", d_zero)

# Relationships.
d_no_company = pick(lost_deals, 5)
for d in d_no_company:
    deals[d]["associations"].pop("companies")
plant("deal_without_company", d_no_company)
d_no_contact = pick(lost_deals, 4)
for d in d_no_contact:
    deals[d]["associations"].pop("contacts")
plant("deal_without_contact", d_no_contact)

c_no_company = []
for _ in range(7):
    host = rng.choice(list(companies))
    dom = companies[host]["properties"]["domain"] or "mailbox.example"
    cid = make_contact(None, rng.choice(ACTIVE), days_ago(rng.randint(5, 200)), domain=dom)
    contacts[cid]["properties"]["lifecyclestage"] = rng.choice(["subscriber", "lead"])
    used.add(cid)
    c_no_company.append(cid)
plant("contact_without_company", c_no_company + [p[1] for p in orphan_dups])

co_empty = []
for _ in range(3):
    base, kind = new_company_name()
    cid = make_company(base, kind, rng.choice(ACTIVE), days_ago(rng.randint(30, 300)))
    used.add(cid)
    co_empty.append(cid)
plant("company_without_contacts", co_empty)

# Timeliness.
d_stale = pick([d for d in open_deals if deals[d]["properties"]["pipeline"] == SALES], 6)
for d in d_stale:
    limit = STALE.get(deals[d]["properties"]["dealstage"], STALE_DEFAULT)
    deals[d]["properties"]["notes_last_updated"] = ts(days_ago(limit + rng.randint(10, 60)))
plant("stale_open_deal", d_stale)
d_past_due = pick(open_deals, 5)
for d in d_past_due:
    deals[d]["properties"]["closedate"] = ts(days_ago(rng.randint(5, 40)))
plant("open_deal_past_close_date", d_past_due)

# Ownership.
c_no_owner = pick(dealless_contacts, 5)
for c in c_no_owner:
    contacts[c]["properties"]["hubspot_owner_id"] = None
plant("contact_no_owner", c_no_owner)
co_no_owner = pick(companies, 3)
for c in co_no_owner:
    companies[c]["properties"]["hubspot_owner_id"] = None
plant("company_no_owner", co_no_owner)
d_no_owner = pick(open_deals, 4)
for d in d_no_owner:
    deals[d]["properties"]["hubspot_owner_id"] = None
plant("open_deal_no_owner", d_no_owner)

inactive = pick(dealless_contacts, 4) + pick(companies, 2) + pick(open_deals, 3)
for rid in inactive:
    rec = contacts.get(rid) or companies.get(rid) or deals.get(rid)
    rec["properties"]["hubspot_owner_id"] = rng.choice(ARCHIVED)
# Closed deals owned by a departed rep are history, not a finding.
for d in pick(won_deals, 3):
    deals[d]["properties"]["hubspot_owner_id"] = rng.choice(ARCHIVED)
plant("inactive_owner", inactive)

c_mismatch = pick([c for c in dealless_contacts if assoc(contacts[c], "companies")
                   and assoc(contacts[c], "companies")[0] not in used], 5)
for c in c_mismatch:
    co_owner = companies[assoc(contacts[c], "companies")[0]]["properties"]["hubspot_owner_id"]
    contacts[c]["properties"]["hubspot_owner_id"] = rng.choice([o for o in ACTIVE if o != co_owner])
plant("contact_company_owner_mismatch", c_mismatch)

# Lifecycle.
won_contacts = [c for c, ds in contact_deals.items() if any(status(deals[d]) == "won" for d in ds)]
c_won_not_customer = pick(won_contacts, 5)
for c in c_won_not_customer:
    contacts[c]["properties"]["lifecyclestage"] = "salesqualifiedlead"
plant("won_deal_contact_not_customer", c_won_not_customer)

won_companies = [co for co, ds in company_deals.items() if any(status(deals[d]) == "won" for d in ds)
                 and not set(ds) & set(d_no_company)]
co_won_not_customer = pick(won_companies, 3)
for co in co_won_not_customer:
    companies[co]["properties"]["lifecyclestage"] = "opportunity"
plant("won_deal_company_not_customer", co_won_not_customer)

no_win_companies = {co for co in companies if not any(status(deals[d]) == "won" for d in company_deals.get(co, []))}
c_fake_customer = pick([c for c in dealless_contacts if assoc(contacts[c], "companies")
                        and assoc(contacts[c], "companies")[0] in no_win_companies], 3)
for c in c_fake_customer:
    contacts[c]["properties"]["lifecyclestage"] = "customer"
plant("customer_without_won_deal", c_fake_customer)

lead_companies = {co for co in companies if companies[co]["properties"]["lifecyclestage"] == "lead"}
c_ahead = pick([c for c in dealless_contacts if assoc(contacts[c], "companies")
                and assoc(contacts[c], "companies")[0] in lead_companies], 4)
for c in c_ahead:
    contacts[c]["properties"]["lifecyclestage"] = rng.choice(["salesqualifiedlead", "opportunity"])
plant("contact_ahead_of_company", c_ahead)

# ------------------------------------------------------------------ write
for coll in (contacts, companies, deals):
    for rec in coll.values():
        rec["createdAt"] = rec["properties"]["createdate"]
        rec["updatedAt"] = rec["properties"].get("lastmodifieddate") or rec["properties"].get("hs_lastmodifieddate")

OUT.mkdir(exist_ok=True)


def dump(name, body):
    with open(OUT / name, "w", encoding="utf-8") as fh:
        json.dump(body, fh, indent=1)
        fh.write("\n")


def by_id(coll):
    return [coll[k] for k in sorted(coll, key=int)]


dump("contacts.json", {"results": by_id(contacts)})
dump("companies.json", {"results": by_id(companies)})
dump("deals.json", {"results": by_id(deals)})
dump("owners.json", {"results": owners})
dump("pipelines_deals.json", {"results": PIPELINES})
dump("meta.json", {"portal_name": "Ashgrove Pump & Valve (fictional)",
                   "as_of": AS_OF.isoformat(), "seed": SEED})
dump("planted_issues.json", {k: sorted(v, key=lambda x: int(x) if isinstance(x, str) else int(x[1]))
                             for k, v in planted.items()})
print(f"{len(contacts)} contacts, {len(companies)} companies, {len(deals)} deals, {len(owners)} owners")
print(f"{sum(len(v) for k, v in planted.items() if not k.endswith('_pairs'))} planted findings across {len([k for k in planted if not k.endswith('_pairs')])} checks")
