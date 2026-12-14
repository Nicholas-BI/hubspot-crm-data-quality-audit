"""Load a portal snapshot (contacts, companies, deals, owners, pipelines)."""

from __future__ import annotations

from dataclasses import dataclass, field

CONTACT_PROPERTIES = [
    "email", "firstname", "lastname", "jobtitle", "phone", "lifecyclestage",
    "hubspot_owner_id", "createdate", "lastmodifieddate",
]
COMPANY_PROPERTIES = [
    "name", "domain", "industry", "city", "state", "country", "lifecyclestage",
    "hubspot_owner_id", "createdate", "hs_lastmodifieddate",
]
DEAL_PROPERTIES = [
    "dealname", "amount", "dealstage", "pipeline", "closedate", "hubspot_owner_id",
    "createdate", "hs_lastmodifieddate", "notes_last_updated",
]


@dataclass
class Record:
    id: str
    props: dict
    assoc: dict = field(default_factory=dict)  # e.g. {"companies": ["123", ...]}

    def get(self, name: str):
        return self.props.get(name)

    def linked(self, object_type: str) -> list[str]:
        return self.assoc.get(object_type, [])


@dataclass
class Stage:
    id: str
    label: str
    is_closed: bool
    is_won: bool


@dataclass
class Pipeline:
    id: str
    label: str
    stages: dict  # stage id -> Stage


@dataclass
class Owner:
    id: str
    name: str
    email: str
    archived: bool


@dataclass
class Portal:
    contacts: dict
    companies: dict
    deals: dict
    owners: dict
    pipelines: dict
    source: str = "mock"
    api_calls: int = 0
    company_contacts: dict = field(default_factory=dict)  # company id -> contact ids
    contact_deals: dict = field(default_factory=dict)  # contact id -> deal ids
    company_deals: dict = field(default_factory=dict)  # company id -> deal ids

    def stage(self, deal: Record) -> Stage | None:
        pipeline = self.pipelines.get(deal.get("pipeline") or "")
        if pipeline is None:
            return None
        return pipeline.stages.get(deal.get("dealstage") or "")

    def is_open(self, deal: Record) -> bool:
        st = self.stage(deal)
        return st is not None and not st.is_closed

    def is_won(self, deal: Record) -> bool:
        st = self.stage(deal)
        return st is not None and st.is_won

    def owner_active(self, owner_id: str | None) -> bool:
        owner = self.owners.get(owner_id or "")
        return owner is not None and not owner.archived


class HubSpotClient:
    def __init__(self, transport, page_size: int = 100):
        self.t = transport
        self.page_size = page_size

    def _pages(self, path: str, params: dict):
        params = dict(params, limit=self.page_size)
        while True:
            body = self.t.get(path, params)
            yield from body.get("results", [])
            after = body.get("paging", {}).get("next", {}).get("after")
            if not after:
                return
            params["after"] = after

    def objects(self, object_type: str, properties: list[str], associations: list[str]) -> dict:
        params = {"properties": ",".join(properties), "archived": "false"}
        if associations:
            params["associations"] = ",".join(associations)
        records = {}
        for raw in self._pages(f"/crm/v3/objects/{object_type}", params):
            assoc = {}
            for kind, block in (raw.get("associations") or {}).items():
                ids: list[str] = []
                for row in block.get("results", []):
                    # The API can list one link twice (labeled and unlabeled).
                    if str(row["id"]) not in ids:
                        ids.append(str(row["id"]))
                assoc[kind] = ids
            records[str(raw["id"])] = Record(str(raw["id"]), raw.get("properties") or {}, assoc)
        return records

    def owners(self) -> dict:
        owners = {}
        for archived in ("false", "true"):
            for raw in self._pages("/crm/v3/owners", {"archived": archived}):
                name = f"{raw.get('firstName') or ''} {raw.get('lastName') or ''}".strip()
                owners[str(raw["id"])] = Owner(str(raw["id"]), name or raw.get("email", ""),
                                               raw.get("email", ""), bool(raw.get("archived")))
        return owners

    def pipelines(self) -> dict:
        out = {}
        for raw in self.t.get("/crm/v3/pipelines/deals").get("results", []):
            stages = {}
            for s in raw.get("stages", []):
                meta = s.get("metadata") or {}
                closed = str(meta.get("isClosed", "false")).lower() == "true"
                try:
                    prob = float(meta.get("probability", 0))
                except (TypeError, ValueError):
                    prob = 0.0
                stages[str(s["id"])] = Stage(str(s["id"]), s.get("label", s["id"]), closed, closed and prob >= 1.0)
            out[str(raw["id"])] = Pipeline(str(raw["id"]), raw.get("label", raw["id"]), stages)
        return out

    def load_portal(self, source: str) -> Portal:
        portal = Portal(
            contacts=self.objects("contacts", CONTACT_PROPERTIES, ["companies"]),
            companies=self.objects("companies", COMPANY_PROPERTIES, []),
            deals=self.objects("deals", DEAL_PROPERTIES, ["companies", "contacts"]),
            owners=self.owners(),
            pipelines=self.pipelines(),
            source=source,
        )
        for cid in portal.companies:
            portal.company_contacts[cid] = []
        for contact in portal.contacts.values():
            for co in contact.linked("companies"):
                portal.company_contacts.setdefault(co, []).append(contact.id)
        for deal in portal.deals.values():
            for c in deal.linked("contacts"):
                portal.contact_deals.setdefault(c, []).append(deal.id)
            for co in deal.linked("companies"):
                portal.company_deals.setdefault(co, []).append(deal.id)
        portal.api_calls = getattr(self.t, "calls", 0)
        return portal
