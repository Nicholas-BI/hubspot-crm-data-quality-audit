# HubSpot CRM data quality audit

[![tests](https://github.com/Nicholas-BI/hubspot-crm-data-quality-audit/actions/workflows/ci.yml/badge.svg)](https://github.com/Nicholas-BI/hubspot-crm-data-quality-audit/actions/workflows/ci.yml) **Python 3.12 · HubSpot API · no runtime dependencies** · [Project write-up](https://nicholas-bi.github.io/portfolio-site/projects/hubspot-audit.html) · Part of [Nicholas Kimber's portfolio](https://nicholas-bi.github.io/portfolio-site/)

A read-only audit tool that pulls contacts, companies, deals, owners and pipelines from HubSpot, runs 23 data-quality checks, and writes a scored report with a fix for every problem it finds: an HTML page for people and CSV files for whoever does the cleanup.

It runs against a mock HubSpot API built from local fixtures by default, so anyone can try it in a few seconds with no account. Give it a private app token and it audits a real portal with the same code. It never writes to HubSpot.

**All data here is fictional.** "Ashgrove Pump & Valve" is a made-up seller of industrial pumps. Every company, person, owner and dollar figure is generated from a fixed random seed by [`generate/generate_fixtures.py`](generate/generate_fixtures.py), and company domains use the reserved `.example` top-level domain.

![Scored HubSpot data-quality audit report](docs/images/hubspot-audit-report.png)

*The scored audit report, with a fix for every finding.*

## The problem

A CRM decays quietly. Nobody decides to let it happen; it's the sum of small gaps:

- A rep leaves and their accounts keep pointing at a deactivated user, so nobody gets the follow-up tasks.
- A deal sits in "Contract Sent" for two months and a close date from October still counts toward the forecast.
- An import creates "Brightfield Controls" next to "Brightfield Controls, Inc.", and the account's contacts and deals are split between them.
- Deals close won, but the contacts on them are still "Sales Qualified Lead", so marketing keeps sending them prospect emails.

Each one is small. Together they decide whether the pipeline report, the forecast and the customer count can be trusted. A HubSpot admin needs a way to see them all at once, ranked by what matters, with a clear next step for each, and to rerun the same checks after cleanup to show the improvement.

## What it checks

| Category | Check | Severity | Planted in the sample |
|---|---|---|---:|
| Uniqueness | Duplicate contacts (same person, same company or email domain) | medium | 6 |
| | Duplicate companies (same cleaned domain or cleaned name) | high | 5 |
| Completeness | Contacts missing required properties | medium | 7 |
| | Companies missing required properties | medium | 9 |
| | Deals missing required properties | high | 6 |
| Validity | Malformed email addresses | medium | 4 |
| | Deals in a stage that isn't in their pipeline | high | 2 |
| | Closed-won deals with a $0 amount | high | 3 |
| Relationships | Deals with no company | high | 5 |
| | Deals with no contact | low | 4 |
| | Contacts with no company | medium | 9 |
| | Companies with no contacts | low | 3 |
| Timeliness | Open deals with no activity past their stage's limit | high | 6 |
| | Open deals past their close date | high | 5 |
| Ownership | Contacts with no owner | medium | 5 |
| | Companies with no owner | high | 3 |
| | Open deals with no owner | high | 4 |
| | Records owned by a deactivated user | high | 9 |
| | Contact owner differs from company owner | low | 5 |
| Lifecycle | Contacts on a won deal not marked Customer | medium | 5 |
| | Companies with a won deal not marked Customer | medium | 3 |
| | Customers with no won deal behind them | low | 3 |
| | Contacts further along the funnel than their company | low | 4 |

A few of these encode things you only learn by running HubSpot day to day:

- **HubSpot already blocks two contacts with the same email**, so an exact-email check finds nothing. The duplicates that get through have *different* emails: `jsmith@` and `john.smith@` at the same company, or a form fill that never got linked to the account. The check matches on the person's name plus their company, or plus their email domain (ignoring free-mail domains).
- **Companies are only de-duplicated by domain**, so the check cleans domains first (`https://www.x.example/` and `X.EXAMPLE` are the same) and also matches on a cleaned name (Inc., LLC and punctuation removed) to catch the record created without a domain.
- **Closed deals owned by a departed rep are left alone.** That's history and should stay attributed to whoever closed it. Contacts, companies and *open* deals are flagged.
- **The API lists a primary association twice** (once labeled, once unlabeled). The client collapses those so association counts are right.
- **Stale is measured per stage.** Two weeks without activity is normal early on and a red flag at Contract Sent. Limits are set by stage ID, so custom pipelines work too.

## Sample result

```
$ python -m hubspot_audit
Ashgrove Pump & Valve (fictional): 521 contacts, 208 companies, 252 deals (15 API calls)
Overall score 86.5 (B)
  Uniqueness      90.5
  Completeness    86.8
  Validity        92.6
  Relationships   91.1
  Timeliness      64.7
  Ownership       89.2
  Lifecycle       85.4
115 findings. Report: output/report.html
```

The HTML report opens with a "Start here" list, the checks costing the most points. For the sample portal:

1. **Open deals with no recent activity:** 6 of 78 (7.7%). Ask the owner to log a next step or close the deal lost; a workflow can create a task when a deal goes quiet.
2. **Open deals past their close date:** 5 of 78 (6.4%). Have the owner set a real close date or close the deal.
3. **Open deals with no owner:** 4 of 78 (5.1%). Assign a deal owner, usually the company owner.
4. **Companies missing required properties:** 9 of 208 (4.3%). Require domain and industry on creation and backfill.
5. **Closed-won deals with a $0 amount:** 3 of 114 (2.6%). Enter the amount that was won.

Then a score per category, every check with its failure rate, open deals by owner, and for each check why it matters, how to fix it, and the records that failed (linked to the record in HubSpot when you pass `--portal-id`).

## How it's scored

- Each check starts at 100 and **loses 5 points for every 1% of its records that fail**, so 20% failing scores 0. Rates are measured against the records the check actually applies to: stale deals against open deals, not all deals.
- Category and overall scores are **weighted by severity**: high counts 3x, medium 2x, low 1x.
- Grades: A at 90+, B 80+, C 70+, D 60+.

A plain "percent clean" score would put almost every portal at 98 or 99 and hide real problems. The steeper penalty makes a 5% problem visible, and the weights keep a missing job title from counting as much as a forecast full of dead deals. Both are settings, not hard-coded.

## Design choices

- **Read-only by design.** The tool only issues GET requests and only asks for read scopes. An audit should never be the thing that changes data; the fixes are for a person (or a reviewed workflow) to make.
- **One client, two transports.** The mock API serves the fixtures the way HubSpot's v3 API does, with `limit`/`after` paging, property selection and inline associations. The client code that pages, collects associations and reads pipeline metadata is the same in mock and live mode, and the tests run the paging logic at a page size of 7 to prove nothing is lost between pages.
- **Won and lost come from pipeline metadata,** not from stage names. HubSpot marks closed stages with `isClosed` and a won stage with probability 1.0, which works for custom pipelines with numeric stage IDs.
- **Each finding says what to do.** A score alone doesn't get a CRM cleaned up. Every check carries why it matters and a specific fix, and `findings.csv` has one row per record so it can be split by owner and handed out.
- **Tests against an answer key.** The generator builds a clean portal, then plants a known set of problems and writes them to [`fixtures/planted_issues.json`](fixtures/planted_issues.json). Each check must find exactly those records: no misses, no false alarms.
- **No dependencies.** It runs on the Python standard library. `pytest` is only needed for the tests.
- **CI-friendly.** `--fail-under 85` exits non-zero when the score drops, so a scheduled job can alert when quality slips.

## How to run

Requires Python 3.10+.

```bash
python -m hubspot_audit                 # audit the mock portal, write output/
python -m pip install -r requirements-dev.txt
python -m pytest                        # 46 tests
python generate/generate_fixtures.py    # rebuild the fixtures (already included)
```

Or `make all`. Other options:

```bash
python -m hubspot_audit --list-checks
python -m hubspot_audit --checks stale_open_deal,open_deal_past_close_date
python -m hubspot_audit --config audit_config.example.json   # your own required fields and stale limits
python -m hubspot_audit --fail-under 85                      # exit 2 if the score is lower
```

## Running it against a real portal

1. In HubSpot, create a private app (a super admin can do this) with these **read-only** scopes:
   - `crm.objects.contacts.read`
   - `crm.objects.companies.read`
   - `crm.objects.deals.read` (deal pipelines should only need this one; if HubSpot asks for another, its error names it)
   - `crm.objects.owners.read`
2. Put the access token in an environment variable. Don't pass it on the command line and don't commit it.

```bash
export HUBSPOT_ACCESS_TOKEN=...          # your private app token
python -m hubspot_audit --live --portal-id 1234567 --out live-output
```

The token is only sent in the `Authorization` header to `api.hubapi.com`; it's never written to the report, the CSVs or an error message. The client backs off on 429 rate-limit responses using `Retry-After`. If HubSpot rejects a call for a missing scope, the error includes HubSpot's own message, which names the scope. `live-output/` is in `.gitignore` so real customer data doesn't end up in a commit.

Stage-based staleness uses the deal's **Last Activity Date** (`notes_last_updated`), falling back to the create date. Set your own pipelines' stage IDs and limits in a config file; anything not listed uses `stale_days_default`.

## Output

| File | What's in it |
|---|---|
| `report.html` | The scored report: start-here list, category scores, every check, open deals by owner, details and fixes |
| `findings.csv` | One row per failing record: check, severity, record ID and name, the problem, related records, the fix, a HubSpot link |
| `summary.csv` | One row per check: population, failures, rate, score |
| `summary.json` | Overall and category scores, for tracking over time or failing a build |

## Layout

```
hubspot_audit/
  transport.py   LiveTransport (HubSpot API) and FixtureTransport (mock API), same interface
  client.py      paging, associations, owners, pipelines -> one Portal snapshot
  checks.py      the 23 checks, each with severity, why it matters and the fix
  scoring.py     check, category and overall scores
  report.py      HTML, CSV and JSON output
  config.py      required properties, stale limits, scoring settings
  cli.py         python -m hubspot_audit
generate/        seeded generator for the fictional portal and its answer key
fixtures/        API-shaped JSON: contacts, companies, deals, owners, pipelines, planted_issues
tests/           rule-by-rule answer-key tests, paging, the live client, scoring, CLI
output/          the sample report
```

## Next steps

- **Write-back as tasks, not edits:** create a HubSpot task on each record for its owner, so cleanup lands in the queue of the person who can fix it.
- **History:** keep each run's `summary.json` and chart the score over time, by owner and by check.
- **More objects:** tickets, line items and custom objects, plus property-level checks driven from the portal's own property definitions (enumeration values that no longer exist, required fields per pipeline stage).
- **ERP cross-checks:** pair it with a reconciliation against the ERP's customer list and orders so "customer" in HubSpot means "bought something" in the system of record.
- **Merge suggestions with confidence:** score candidate duplicates (name similarity, shared phone, shared deals) and export a review list in the shape HubSpot's merge tools expect.

## About the data

The generator models a small B2B portal: 521 contacts, 208 companies, 252 deals across a sales pipeline and a service-renewals pipeline, 12 owners of whom 2 have left. It first builds a consistent portal (every deal linked, lifecycle stages matching deal outcomes, owners aligned with their accounts), then plants 115 problems across all 23 checks. Names are random combinations of common words, and city names are real places used only for realism. Any resemblance to a real business is coincidence.

---

Part of the portfolio of Nicholas Kimber, systems analyst and Power BI developer: [project write-up](https://nicholas-bi.github.io/portfolio-site/projects/hubspot-audit.html) · [portfolio site](https://nicholas-bi.github.io/portfolio-site/).

## License

MIT. See [LICENSE](LICENSE).

## Author

Built by Nicholas Kimber, systems analyst and Power BI developer. More projects and my resume are on my [portfolio site](https://nicholas-bi.github.io/portfolio-site/), and I'm on [LinkedIn](https://www.linkedin.com/in/nicholas-kimber-12b73a276).
