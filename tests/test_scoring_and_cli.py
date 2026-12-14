import csv
import json

import pytest

from hubspot_audit.cli import main
from hubspot_audit.config import load_config
from hubspot_audit.normalize import company_name_key, domain_key, valid_email
from hubspot_audit.scoring import check_score, grade

from .conftest import FIXTURES


@pytest.mark.parametrize("failed,population,expected", [(0, 100, 100), (1, 100, 95), (10, 100, 50), (30, 100, 0), (5, 0, 100)])
def test_check_score(failed, population, expected):
    assert check_score(failed, population, 5)[1] == pytest.approx(expected)


def test_grades():
    assert [grade(s) for s in (95, 85, 75, 65, 10)] == ["A", "B", "C", "D", "F"]


def test_normalizers():
    assert domain_key("https://WWW.Brightfield.example/contact") == "brightfield.example"
    assert company_name_key("Brightfield Controls, Inc.") == company_name_key("BRIGHTFIELD CONTROLS")
    assert valid_email("a.b@c.example") and not valid_email("a b@c.example") and not valid_email("x@@c.example")


def test_config_override_merges(tmp_path):
    path = tmp_path / "cfg.json"
    path.write_text(json.dumps({"stale_days_by_stage": {"contractsent": 7}}))
    cfg = load_config(str(path))
    assert cfg["stale_days_by_stage"]["contractsent"] == 7
    assert cfg["stale_days_by_stage"]["qualifiedtobuy"] == 30


def test_cli_writes_reports(tmp_path, planted):
    assert main(["--fixtures", str(FIXTURES), "--out", str(tmp_path)]) == 0
    for name in ("report.html", "findings.csv", "summary.csv", "summary.json"):
        assert (tmp_path / name).exists()
    rows = list(csv.DictReader(open(tmp_path / "findings.csv", encoding="utf-8")))
    expected = sum(len(v) for k, v in planted.items() if not k.endswith("_pairs"))
    assert len(rows) == expected
    html = (tmp_path / "report.html").read_text()
    assert "Start here" in html and "Ashgrove" in html


def test_cli_fail_under_for_ci(tmp_path):
    assert main(["--fixtures", str(FIXTURES), "--out", str(tmp_path), "--fail-under", "99"]) == 2


def test_cli_can_run_a_subset(tmp_path):
    assert main(["--fixtures", str(FIXTURES), "--out", str(tmp_path), "--checks", "invalid_email"]) == 0
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert list(summary["checks"]) == ["invalid_email"]
