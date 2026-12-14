"""Audit settings. Override any of these with a JSON file passed as --config."""

from __future__ import annotations

import copy
import json

DEFAULTS = {
    # Properties every record should have. Owner is covered by its own checks.
    "required_properties": {
        "contacts": ["email", "firstname", "lastname", "lifecyclestage"],
        "companies": ["name", "domain", "industry", "country"],
        "deals": ["dealname", "amount", "closedate", "dealstage"],
    },
    # Days without logged activity before an open deal counts as stale, by stage id.
    "stale_days_by_stage": {
        "appointmentscheduled": 30,
        "qualifiedtobuy": 30,
        "presentationscheduled": 21,
        "decisionmakerboughtin": 21,
        "contractsent": 14,
    },
    "stale_days_default": 30,
    # Scoring: a check loses this many points per 1% of its records that fail.
    "points_per_percent": 5,
    "severity_weights": {"high": 3, "medium": 2, "low": 1},
    # How many records to list under each check in the HTML report.
    "html_rows_per_check": 25,
}

LIFECYCLE_ORDER = [
    "subscriber", "lead", "marketingqualifiedlead", "salesqualifiedlead",
    "opportunity", "customer", "evangelist",
]


def load_config(path: str | None = None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        with open(path, encoding="utf-8") as fh:
            _merge(cfg, json.load(fh))
    return cfg


def _merge(base: dict, override: dict) -> None:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
