"""How the audit talks to HubSpot.

Both transports answer the same question, ``get(path, params) -> dict``, so the
client code that pages through results and reads associations is the same
whether it runs against the local fixtures or a real portal.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_BASE = "https://api.hubapi.com"
TOKEN_ENV = "HUBSPOT_ACCESS_TOKEN"


class HubSpotError(RuntimeError):
    pass


class LiveTransport:
    """Read-only calls to the HubSpot API with a private app access token.

    The token is read from the environment by the CLI and is never written to
    disk, logged or included in the report.
    """

    def __init__(self, token: str, base_url: str = API_BASE, max_retries: int = 5,
                 opener=urllib.request.urlopen, sleep=time.sleep):
        if not token:
            raise HubSpotError(f"No access token. Set {TOKEN_ENV}.")
        self._token = token
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self._open = opener
        self._sleep = sleep
        self.calls = 0

    def __repr__(self) -> str:  # keep the token out of tracebacks and logs
        return f"LiveTransport(base_url={self.base_url!r})"

    def get(self, path: str, params: dict | None = None) -> dict:
        query = urllib.parse.urlencode(params or {}, doseq=True)
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
        request = urllib.request.Request(url, method="GET", headers={
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        })
        for attempt in range(1, self.max_retries + 1):
            self.calls += 1
            try:
                with self._open(request, timeout=30) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as err:
                retryable = err.code == 429 or err.code >= 500
                if not retryable or attempt == self.max_retries:
                    detail = ""
                    try:
                        detail = json.loads(err.read().decode("utf-8")).get("message", "")
                    except Exception:
                        pass
                    if err.code in (401, 403):
                        detail += " (check the token and its read scopes)"
                    raise HubSpotError(f"HubSpot returned {err.code} for {path}: {detail}".strip()) from None
                wait = float(err.headers.get("Retry-After") or 0) or min(2 ** attempt, 30)
                self._sleep(wait)
        raise HubSpotError(f"Gave up on {path}")  # pragma: no cover


class FixtureTransport:
    """Serves local JSON fixtures the way the HubSpot v3 API would.

    It honours ``limit``/``after`` paging, the ``properties`` list and the
    ``associations`` list, so paging and association parsing are exercised
    exactly as they are against a live portal.
    """

    OBJECT_FILES = {"contacts": "contacts.json", "companies": "companies.json", "deals": "deals.json"}
    ALWAYS = {"hs_object_id", "createdate", "lastmodifieddate", "hs_lastmodifieddate"}

    def __init__(self, fixture_dir: str | Path):
        self.dir = Path(fixture_dir)
        self.calls = 0
        self._cache: dict[str, list] = {}

    def _load(self, name: str) -> list:
        if name not in self._cache:
            with open(self.dir / name, encoding="utf-8") as fh:
                self._cache[name] = json.load(fh)["results"]
        return self._cache[name]

    def get(self, path: str, params: dict | None = None) -> dict:
        self.calls += 1
        params = params or {}
        parts = path.strip("/").split("/")
        if parts[:3] == ["crm", "v3", "objects"] and parts[3] in self.OBJECT_FILES:
            return self._page_objects(parts[3], params)
        if parts[:3] == ["crm", "v3", "owners"]:
            archived = str(params.get("archived", "false")).lower() == "true"
            owners = [o for o in self._load("owners.json") if o["archived"] == archived]
            return self._page(owners, params, lambda o: o)
        if parts[:3] == ["crm", "v3", "pipelines"] and parts[3] == "deals":
            return {"results": self._load("pipelines_deals.json")}
        raise HubSpotError(f"Fixture transport has no route for {path}")

    def _page_objects(self, object_type: str, params: dict) -> dict:
        wanted_props = set(_as_list(params.get("properties"))) | self.ALWAYS
        wanted_assoc = set(_as_list(params.get("associations")))

        def shape(record: dict) -> dict:
            out = {k: v for k, v in record.items() if k != "associations"}
            out["properties"] = {k: v for k, v in record["properties"].items() if k in wanted_props}
            assoc = {k: v for k, v in record.get("associations", {}).items() if k in wanted_assoc}
            if assoc:
                out["associations"] = assoc
            return out

        return self._page(self._load(self.OBJECT_FILES[object_type]), params, shape)

    @staticmethod
    def _page(items: list, params: dict, shape) -> dict:
        limit = min(int(params.get("limit", 10)), 100)
        start = int(params.get("after", 0) or 0)
        chunk = items[start:start + limit]
        body = {"results": [shape(i) for i in chunk]}
        if start + limit < len(items):
            nxt = str(start + limit)
            body["paging"] = {"next": {"after": nxt, "link": f"?after={nxt}"}}
        return body


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [v for v in value.split(",") if v]
    out: list[str] = []
    for v in value:
        out.extend(_as_list(v))
    return out
