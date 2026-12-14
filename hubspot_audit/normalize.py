"""Small helpers for comparing names, domains and emails."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

_COMPANY_SUFFIXES = {
    "inc", "incorporated", "llc", "ltd", "limited", "co", "corp", "corporation",
    "company", "the", "lp", "llp", "plc",
}

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")


def blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def person_key(first: str | None, last: str | None) -> str | None:
    full = f"{first or ''} {last or ''}".lower()
    full = re.sub(r"[^a-z ]", "", full)
    full = " ".join(full.split())
    return full or None


def company_name_key(name: str | None) -> str | None:
    if blank(name):
        return None
    words = re.sub(r"[^a-z0-9& ]", " ", name.lower()).replace("&", " and ").split()
    words = [w for w in words if w not in _COMPANY_SUFFIXES]
    return " ".join(words) or None


def domain_key(domain: str | None) -> str | None:
    if blank(domain):
        return None
    d = domain.strip().lower()
    d = re.sub(r"^[a-z]+://", "", d)
    d = d.split("/")[0].split("?")[0]
    if d.startswith("www."):
        d = d[4:]
    return d or None


def valid_email(email: str | None) -> bool:
    return not blank(email) and bool(EMAIL_RE.match(email.strip()))


def email_domain(email: str | None) -> str | None:
    if not valid_email(email):
        return None
    return email.strip().lower().rsplit("@", 1)[1]


def parse_ts(value: str | None) -> datetime | None:
    """Parse a HubSpot timestamp. Handles ISO strings and epoch milliseconds."""
    if blank(value):
        return None
    v = str(value).strip()
    if v.isdigit():
        return datetime.fromtimestamp(int(v) / 1000, tz=timezone.utc)
    if v.endswith("Z"):
        v = v[:-1] + "+00:00"
    try:
        ts = datetime.fromisoformat(v)
    except ValueError:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts


def days_between(earlier: datetime, as_of: date) -> int:
    return (as_of - earlier.astimezone(timezone.utc).date()).days
