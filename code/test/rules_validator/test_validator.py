"""Rules and validator tests against the organisers' sample packs (read from the zip)."""

import csv
import json
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge import rules  # noqa: E402
from synthforge.report import compare_runs  # noqa: E402
from synthforge.validate import validate  # noqa: E402

ZIP = ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data.zip"


@pytest.fixture(scope="session")
def samples(tmp_path_factory):
    target = tmp_path_factory.mktemp("samples")
    with zipfile.ZipFile(ZIP) as archive:
        archive.extractall(target)
    return target / "SynthForge_Sample_Data"


def prepare(samples, tmp_path, pack):
    """Copy a pack's output and return the arguments for validate()."""
    pack_dir = next((samples / "03_sample_packs").glob(f"{pack}_*"))
    out = tmp_path / "output"
    shutil.copytree(pack_dir / "output", out)
    config = json.loads((pack_dir / "input" / "generation_config.json").read_text())
    return (out, samples / config["schema"]["path"], config), pack_dir


@pytest.mark.parametrize("pack", ["P01", "P02", "P03", "P04", "P05"])
def test_sample_pack_reconciles(samples, tmp_path, pack):
    arguments, pack_dir = prepare(samples, tmp_path, pack)
    report = validate(*arguments)
    assert report["missed_defects"] == []
    assert report["unexplained_findings"] == []
    assert report["problems"] == []
    assert report["summary"]["status"] == "PASS"
    reference = json.loads((pack_dir / "output" / "quality_report.json").read_text())
    for key in ("total_records", "valid_records", "validity_rate"):
        assert report["summary"][key] == reference["summary"][key]


@pytest.mark.parametrize("pack", ["P02", "P03", "P04"])
def test_matches_expected_results(samples, tmp_path, pack):
    arguments, pack_dir = prepare(samples, tmp_path, pack)
    report = validate(*arguments)
    expected = json.loads((pack_dir / "expected_results.json").read_text())
    counts = {(c["entity"], c["check"]): c["actual"] for c in report["checks"]}
    assert counts == {(e["entity"], e["check"]): e["count"]
                      for e in expected["expected_failures_by_check"]}


def test_missed_and_unexplained_are_reported(samples, tmp_path):
    arguments, _ = prepare(samples, tmp_path, "P02")
    ledger = arguments[0] / "anomaly_ledger.csv"
    with ledger.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    dropped = rows.pop(next(i for i, r in enumerate(rows) if r["expected_check"] == "enum"))
    rows.append(dict(dropped, record_ref="no-such-record"))
    with ledger.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    report = validate(*arguments, write=False)
    assert report["summary"]["status"] == "FAIL"
    assert len(report["missed_defects"]) == 1
    assert Counter(f["check"] for f in report["unexplained_findings"]) == {"enum": 1}


def test_empty_output_does_not_pass(tmp_path):
    report = validate(tmp_path, {"entities": []}, write=False)
    assert report["summary"]["status"] == "FAIL"


def test_compare_runs(samples, tmp_path):
    arguments, pack_dir = prepare(samples, tmp_path, "P02")
    original = pack_dir / "output"
    assert compare_runs(original, arguments[0])["identical"]
    (arguments[0] / "anomaly_ledger.csv").write_text("changed")
    assert compare_runs(original, arguments[0])["different"] == ["anomaly_ledger.csv"]


@pytest.mark.parametrize("rule, row", [
    ({"type": "compare", "left": "end", "operator": ">=", "right": "start"},
     {"start": "2026-07-01", "end": "2026-07-05"}),
    ({"type": "compare", "left": "end", "operator": ">", "right": "start"},
     {"start": "2026-07-01T10:00:00Z", "end": "2026-07-01T11:00:00Z"}),
    ({"type": "compare", "left": "sent", "operator": "<=", "right": "day"},
     {"sent": "2026-07-01T10:00:00Z", "day": "2026-07-05"}),
    ({"type": "derived_product", "target": "total", "operands": ["q", "p"]},
     {"q": 3, "p": "2.50", "total": "7.50"}),
    ({"type": "conditional_required", "field": "shipped",
      "when": {"field": "status", "in": ["SHIPPED"]}},
     {"status": "SHIPPED", "shipped": "2026-07-01"}),
    ({"type": "min_age", "field": "dob", "reference": "day", "years": 16},
     {"dob": "2000-01-01", "day": "2028-02-29"}),
    ({"type": "max_duration_minutes", "start": "a", "end": "b", "value": 240},
     {"a": "2026-07-01T10:00:00Z", "b": "2026-07-01T11:00:00Z"}),
])
def test_violate_then_enforce(rule, row):
    rule = {"rule_id": "R", **rule}
    assert rules.check(rule, row)
    field, original, injected = rules.violate(rule, row)
    assert row[field] == injected != original
    assert not rules.check(rule, row)
    # A strict comparison or a missing required value needs a generated value.
    if rule["type"] != "conditional_required" and rule.get("operator") != ">":
        rules.enforce(rule, row)
        assert rules.check(rule, row)
