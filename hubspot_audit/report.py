"""Write the audit as CSV files and one self-contained HTML page."""

from __future__ import annotations

import csv
import html
import json
from collections import Counter
from pathlib import Path

from .scoring import grade

OBJECT_TYPE_IDS = {"contacts": "0-1", "companies": "0-2", "deals": "0-3"}


def record_url(portal_id: str | None, object_type: str, record_id: str) -> str | None:
    if not portal_id:
        return None
    return f"https://app.hubspot.com/contacts/{portal_id}/record/{OBJECT_TYPE_IDS[object_type]}/{record_id}"


def write_csv(scores: dict, out_dir: Path, portal_id: str | None = None) -> None:
    with open(out_dir / "summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["check_id", "title", "category", "severity", "population", "failed", "fail_rate", "score", "suggested_fix"])
        for s in scores["checks"]:
            c = s.result.check
            w.writerow([c.id, c.title, c.category, c.severity, s.result.population, s.result.failed,
                        f"{s.rate:.4f}", f"{s.score:.1f}", c.fix])
    with open(out_dir / "findings.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["check_id", "category", "severity", "object_type", "record_id", "record", "detail",
                    "related_ids", "suggested_fix", "hubspot_url"])
        for s in scores["checks"]:
            c = s.result.check
            for f in s.result.findings:
                w.writerow([c.id, c.category, c.severity, f.object_type, f.record_id, f.label, f.detail,
                            ";".join(f.related_ids), c.fix, record_url(portal_id, f.object_type, f.record_id) or ""])


def write_json(scores: dict, meta: dict, out_dir: Path) -> None:
    body = {
        **meta,
        "overall_score": round(scores["overall"], 1),
        "grade": scores["grade"],
        "categories": {k: round(v, 1) for k, v in scores["categories"].items()},
        "checks": {s.result.check.id: {"failed": s.result.failed, "population": s.result.population,
                                       "score": round(s.score, 1)} for s in scores["checks"]},
    }
    (out_dir / "summary.json").write_text(json.dumps(body, indent=2), encoding="utf-8")


def _bar(score: float) -> str:
    tone = "good" if score >= 90 else "ok" if score >= 70 else "bad"
    return f'<div class="bar"><span class="{tone}" style="width:{score:.0f}%"></span></div>'


def write_html(scores: dict, portal, meta: dict, cfg: dict, out_dir: Path, portal_id: str | None = None) -> None:
    e = html.escape
    rows_per = cfg["html_rows_per_check"]
    failed_records = sum(s.result.failed for s in scores["checks"])

    cat_html = "".join(
        f"<tr><td>{e(cat)}</td><td class='num'>{val:.0f}</td><td>{_bar(val)}</td><td>{grade(val)}</td></tr>"
        for cat, val in scores["categories"].items())

    prio_html = "".join(
        f"<li><b>{e(s.result.check.title)}</b>: {s.result.failed} of {s.result.population} "
        f"({s.rate:.1%}). {e(s.result.check.fix)}</li>"
        for s in scores["priorities"][:5]) or "<li>Nothing failed. Nice.</li>"

    table = []
    details = []
    for s in scores["checks"]:
        c, r = s.result.check, s.result
        table.append(
            f"<tr><td><a href='#{c.id}'>{e(c.title)}</a></td><td>{e(c.category)}</td>"
            f"<td><span class='sev {c.severity}'>{c.severity}</span></td>"
            f"<td class='num'>{r.failed}</td><td class='num'>{r.population}</td>"
            f"<td class='num'>{s.rate:.1%}</td><td class='num'>{s.score:.0f}</td></tr>")
        if not r.findings:
            continue
        items = []
        for f in r.findings[:rows_per]:
            url = record_url(portal_id, f.object_type, f.record_id)
            rid = f"<a href='{e(url)}'>{e(f.record_id)}</a>" if url else e(f.record_id)
            items.append(f"<tr><td>{e(f.object_type[:-1])}</td><td>{rid}</td><td>{e(f.label)}</td><td>{e(f.detail)}</td></tr>")
        more = f"<p class='muted'>{r.failed - rows_per} more in findings.csv.</p>" if r.failed > rows_per else ""
        details.append(
            f"<section id='{c.id}'><h3>{e(c.title)} <span class='sev {c.severity}'>{c.severity}</span></h3>"
            f"<p>{e(c.why)}</p><p class='fix'><b>Fix:</b> {e(c.fix)}</p>"
            f"<details><summary>{r.failed} record{'s' if r.failed != 1 else ''}</summary>"
            f"<table><tr><th>Type</th><th>ID</th><th>Record</th><th>Problem</th></tr>{''.join(items)}</table>{more}"
            f"</details></section>")

    open_deals = [d for d in portal.deals.values() if portal.is_open(d)]
    by_owner = Counter(d.get("hubspot_owner_id") or "" for d in open_deals)
    owner_rows = []
    for oid, n in by_owner.most_common():
        owner = portal.owners.get(oid)
        name = owner.name if owner else ("Unassigned" if not oid else f"Unknown ({oid})")
        status = "" if owner and not owner.archived else " <span class='sev high'>inactive</span>" if owner else ""
        owner_rows.append(f"<tr><td>{e(name)}{status}</td><td class='num'>{n}</td></tr>")

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>HubSpot data quality audit</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#1f2328;line-height:1.45}}
h1{{margin-bottom:.2rem}} .muted{{color:#656d76}} table{{border-collapse:collapse;width:100%;margin:.5rem 0 1rem}}
th,td{{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #d0d7de;vertical-align:top}} th{{background:#f6f8fa}}
.num{{text-align:right;font-variant-numeric:tabular-nums}} .score{{display:flex;gap:2rem;align-items:center;margin:1rem 0}}
.big{{font-size:3rem;font-weight:700}} .bar{{background:#eaeef2;height:.6rem;border-radius:.3rem;min-width:120px}}
.bar span{{display:block;height:100%;border-radius:.3rem}} .good{{background:#1a7f37}} .ok{{background:#bf8700}} .bad{{background:#cf222e}}
.sev{{font-size:.75rem;padding:.05rem .4rem;border-radius:.6rem;border:1px solid}} .sev.high{{color:#cf222e}} .sev.medium{{color:#9a6700}} .sev.low{{color:#656d76}}
section{{border-top:1px solid #d0d7de;padding-top:.5rem}} .fix{{background:#f6f8fa;padding:.5rem;border-radius:.4rem}}
</style></head><body>
<h1>HubSpot data quality audit</h1>
<p class="muted">{e(meta['portal_name'])} &middot; source: {e(meta['source'])} &middot; as of {e(meta['as_of'])} &middot;
{len(portal.contacts)} contacts, {len(portal.companies)} companies, {len(portal.deals)} deals, {len(portal.owners)} owners</p>
<div class="score"><div><div class="big">{scores['overall']:.0f}</div><div class="muted">overall score, grade {scores['grade']}</div></div>
<div class="muted">{failed_records} findings across {sum(1 for s in scores['checks'] if s.result.failed)} of {len(scores['checks'])} checks.
A check loses {cfg['points_per_percent']} points for every 1% of records that fail it; overall and category scores weight high-severity checks 3x and medium 2x.</div></div>
<h2>Start here</h2><ol>{prio_html}</ol>
<h2>By category</h2><table><tr><th>Category</th><th class="num">Score</th><th></th><th>Grade</th></tr>{cat_html}</table>
<h2>All checks</h2><table><tr><th>Check</th><th>Category</th><th>Severity</th><th class="num">Failed</th><th class="num">Checked</th><th class="num">Rate</th><th class="num">Score</th></tr>{''.join(table)}</table>
<h2>Open deals by owner</h2><table><tr><th>Owner</th><th class="num">Open deals</th></tr>{''.join(owner_rows)}</table>
<h2>Details and fixes</h2>{''.join(details)}
<p class="muted">Generated by hubspot-audit. Read-only: this tool never writes to HubSpot. Full record lists are in findings.csv.</p>
</body></html>"""
    (out_dir / "report.html").write_text(page, encoding="utf-8")
