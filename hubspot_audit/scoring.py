"""Turn check results into scores people can track over time.

A check starts at 100 and loses ``points_per_percent`` points for every 1% of
its records that fail (5 by default, so 20% failing scores 0). Category and
overall scores are averages weighted by severity, so a high-severity check
counts three times as much as a low one.
"""

from __future__ import annotations

from dataclasses import dataclass

CATEGORY_ORDER = ["Uniqueness", "Completeness", "Validity", "Relationships", "Timeliness", "Ownership", "Lifecycle"]


@dataclass
class Scored:
    result: object
    rate: float
    score: float
    weight: int


def check_score(failed: int, population: int, points_per_percent: float) -> tuple[float, float]:
    if population <= 0:
        return 0.0, 100.0
    rate = failed / population
    return rate, max(0.0, 100.0 - points_per_percent * rate * 100)


def grade(score: float) -> str:
    for cutoff, letter in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
        if score >= cutoff:
            return letter
    return "F"


def _weighted(items: list[Scored]) -> float:
    total = sum(s.weight for s in items)
    return sum(s.score * s.weight for s in items) / total if total else 100.0


def score_results(results, cfg) -> dict:
    scored = []
    for r in results:
        rate, score = check_score(r.failed, r.population, cfg["points_per_percent"])
        scored.append(Scored(r, rate, score, cfg["severity_weights"][r.check.severity]))
    categories = {}
    for cat in CATEGORY_ORDER + sorted({s.result.check.category for s in scored} - set(CATEGORY_ORDER)):
        items = [s for s in scored if s.result.check.category == cat]
        if items:
            categories[cat] = _weighted(items)
    overall = _weighted(scored)
    # Where to start: the checks costing the most weighted points.
    priorities = sorted((s for s in scored if s.result.failed),
                        key=lambda s: (100 - s.score) * s.weight, reverse=True)
    return {"checks": scored, "categories": categories, "overall": overall,
            "grade": grade(overall), "priorities": priorities}
