"""Command line entry point: python -m hubspot_audit"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from .checks import REGISTRY, run_checks
from .client import HubSpotClient
from .config import load_config
from .report import write_csv, write_html, write_json
from .scoring import score_results
from .transport import TOKEN_ENV, FixtureTransport, HubSpotError, LiveTransport

DEFAULT_FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="hubspot_audit", description="Read-only data quality audit for a HubSpot CRM.")
    p.add_argument("--live", action="store_true",
                   help=f"Audit a real portal. Reads a private app token from {TOKEN_ENV}.")
    p.add_argument("--fixtures", default=str(DEFAULT_FIXTURES), help="Fixture folder for mock mode.")
    p.add_argument("--out", default="output", help="Where to write report.html and the CSV files.")
    p.add_argument("--config", help="JSON file overriding the default settings.")
    p.add_argument("--as-of", help="Date to measure staleness from (YYYY-MM-DD). Default: today, or the fixture snapshot date.")
    p.add_argument("--portal-id", help="Hub ID, used only to link findings to records in HubSpot.")
    p.add_argument("--checks", help="Comma-separated check ids to run (default: all).")
    p.add_argument("--fail-under", type=float, help="Exit with status 2 if the overall score is below this.")
    p.add_argument("--list-checks", action="store_true", help="List the checks and exit.")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.list_checks:
        for c in REGISTRY:
            print(f"{c.id:34} {c.category:13} {c.severity:7} {c.title}")
        return 0

    cfg = load_config(args.config)
    if args.live:
        transport = LiveTransport(os.environ.get(TOKEN_ENV, ""))
        source, portal_name, snapshot = "live HubSpot API", f"Portal {args.portal_id or ''}".strip(), None
    else:
        transport = FixtureTransport(args.fixtures)
        meta_path = Path(args.fixtures) / "meta.json"
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        source, portal_name, snapshot = "mock API (local fixtures)", meta.get("portal_name", "Mock portal"), meta.get("as_of")
        args.portal_id = args.portal_id or meta.get("portal_id")

    as_of = date.fromisoformat(args.as_of or snapshot or datetime.now(timezone.utc).date().isoformat())

    try:
        portal = HubSpotClient(transport).load_portal(source)
    except HubSpotError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    only = args.checks.split(",") if args.checks else None
    results = run_checks(portal, cfg, as_of, only)
    scores = score_results(results, cfg)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = {"portal_name": portal_name, "source": source, "as_of": as_of.isoformat(),
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "api_calls": portal.api_calls}
    write_csv(scores, out, args.portal_id)
    write_json(scores, meta, out)
    write_html(scores, portal, meta, cfg, out, args.portal_id)

    print(f"{portal_name}: {len(portal.contacts)} contacts, {len(portal.companies)} companies, "
          f"{len(portal.deals)} deals ({portal.api_calls} API calls)")
    print(f"Overall score {scores['overall']:.1f} ({scores['grade']})")
    for cat, val in scores["categories"].items():
        print(f"  {cat:14} {val:5.1f}")
    print(f"{sum(s.result.failed for s in scores['checks'])} findings. Report: {out / 'report.html'}")

    if args.fail_under is not None and scores["overall"] < args.fail_under:
        print(f"Score is below {args.fail_under}", file=sys.stderr)
        return 2
    return 0
