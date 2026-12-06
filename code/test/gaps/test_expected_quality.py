"""manifest.expected_quality: what the validator should find, in the organisers' shape.

From the organisers' own ledgers it rebuilds their manifests exactly (P01-P05), and on our four demo
packs it equals what the validator then measures.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from synthforge.pack import expected_quality

from .test_demos import CONFIGS, make

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = sorted(ROOT.glob("docs/Data and FAQs/**/03_sample_packs"))


@pytest.mark.skipif(not SAMPLES, reason="organisers' sample data not unzipped")
def test_rebuilds_organiser_manifests():
    for pack in ("P01", "P02", "P03", "P04", "P05"):
        folder = next(SAMPLES[0].glob(pack + "_*"))
        manifest = json.loads((folder / "output/manifest.json").read_text())
        ledger = list(csv.DictReader(open(folder / "output/anomaly_ledger.csv", encoding="utf-8")))
        assert expected_quality(ledger, manifest["record_counts"]) == manifest["expected_quality"], pack


def test_rules_by_hand():
    ledger = [
        {"entity": "t", "case_class": "bad", "expected_check": "range", "record_position": "1"},
        {"entity": "t", "case_class": "bad", "expected_check": "enum", "record_position": "1"},      # same row
        {"entity": "t", "case_class": "bad", "expected_check": "none", "record_position": "2"},      # dup original
        {"entity": "t", "case_class": "bad", "expected_check": "checkpoint_continuity", "record_position": ""},
        {"entity": "t", "case_class": "anomaly", "expected_check": "outlier", "record_position": "3"},
        {"entity": "t", "case_class": "boundary_valid", "expected_check": "none", "record_position": "4"},
    ]
    got = expected_quality(ledger, {"t": 10, "u": 0})
    assert got == {"validity_rate": {"t": 0.9, "u": 1.0}, "deliberate_findings": 4}


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.stem)
def test_expected_equals_measured_on_demos(path, tmp_path):
    res, _, _ = make(path, tmp_path / "p")
    expected = res.manifest["expected_quality"]["validity_rate"]
    report = json.loads((res.pack_root / "output/quality_report.json").read_text())
    measured = {m["entity"]: m["validity_rate"] for m in report["quality_mix"]}
    assert expected == pytest.approx(measured, abs=1e-4)
    assert res.manifest["expected_quality"]["deliberate_findings"] == report["summary"]["deliberate_failures_expected"]
