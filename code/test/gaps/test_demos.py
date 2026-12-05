"""Gap H: the four reusable sample configurations (ETL, pipeline, API, web form) on our own fictional schemas.

Each one: passes the privacy gate and pre-flight, gives a pack the validator passes with 0 missed and 0
unexplained, and reruns to the same fingerprint. Plus the fixes these demos exposed: rule order in the
generator (presence rules, then chained compares) and percent-to-ratio schema drift.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from synthforge import privacy, rules
from synthforge.generate import generate
from synthforge.planner import default_stages
from synthforge.planner.preflight import preflight
from synthforge.report.coverage import coverage
from synthforge.runner import run
from synthforge.validate import validate

ROOT = Path(__file__).resolve().parents[3]
CONFIGS = sorted((ROOT / "samples" / "configs").glob("*.json"))


def load(path):
    cfg = json.loads(path.read_text())
    schema = json.loads((ROOT / cfg["schema"]["path"]).read_text())
    drift = next((json.loads((ROOT / d["params"]["to_schema"]).read_text()) for d in cfg.get("defects", [])
                  if d["defect_id"] == "SCHEMA_DRIFT"), None)
    return cfg, schema, drift


def make(path, out):
    cfg, schema, drift = load(path)
    stages = default_stages(validate=lambda root: validate(root, schema, cfg, drift_schemas=[drift] if drift else ()))
    return run(schema, cfg, out, stages, drift_schema=drift), cfg, schema


def test_four_configs_one_per_use_case():
    modes = {load(p)[0].get("mode", "dataset") for p in CONFIGS}
    assert len(CONFIGS) == 4 and modes == {"dataset", "pipeline", "api"}
    assert {p.name.split("_")[0] for p in CONFIGS} == {"etl", "pipeline", "api", "form"}


def test_copies_match_their_originals():
    for copy, original in (("etl_library_loans.json", "etl/config_defects.json"),
                           ("api_hotel_bookings.json", "api/api_hotel_bookings_negative.json"),
                           ("api_hotel_bookings.json", "api/config.json"),
                           ("form_workshop_signup.json", "form/config.json"),
                           ("pipeline_greenhouse_readings.json", "pipeline/config.json")):
        assert (ROOT / "samples/configs" / copy).read_text() == (ROOT / "samples" / original).read_text(), copy


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.stem)
def test_definitions_are_fictional_and_preflight_clean(path):
    cfg, schema, drift = load(path)
    for label, data in (("config", cfg), ("schema", schema), ("drift", drift)):
        if data is not None:
            gate = privacy.check_upload(json.dumps(data), f"{label}.json")
            assert gate.ok, (label, gate.issues)
    if cfg.get("mode", "dataset") == "dataset":
        report = preflight(schema, cfg)
        assert report["ok"] and report["problems"] == [], report
        assert not [w for w in report["warnings"] if "can place" in w["reason"]], report["warnings"]


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.stem)
def test_pack_passes_and_reruns_identically(path, tmp_path):
    res, cfg, schema = make(path, tmp_path / "a")
    summary = res.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    assert res.manifest["results"]["problems"] == [] and res.ledger_rows > 0
    again, _, _ = make(path, tmp_path / "b")
    assert again.manifest["fingerprint"] == res.manifest["fingerprint"]
    ledger = list(csv.DictReader(open(res.pack_root / "output/anomaly_ledger.csv", encoding="utf-8")))
    assert len(ledger) == res.ledger_rows
    if cfg.get("mode", "dataset") == "dataset":
        assert coverage(schema, ledger)["tested"] > 0


def test_pipeline_drift_converts_percent_to_ratio(tmp_path):
    res, _, _ = make(ROOT / "samples/configs/pipeline_greenhouse_readings.json", tmp_path / "p")
    rows = [json.loads(line) for p in sorted((res.pack_root / "output/data").rglob("*.jsonl"))
            for line in p.read_text().splitlines()]
    v2 = [r for r in rows if r.get("schema_version") == "2.0.0"]
    assert v2 and all("humidity_pct" not in r for r in v2)
    assert all(0 <= r["humidity_ratio"] <= 1 for r in v2 if r.get("humidity_ratio") is not None)
    assert any("co2_ppm" in r for r in v2)
    assert (res.pack_root / "output/data/_checkpoints.jsonl").is_file() or list(res.pack_root.rglob("_checkpoints.jsonl"))


def test_form_clean_twin_and_formats(tmp_path):
    res, _, _ = make(ROOT / "samples/configs/form_workshop_signup.json", tmp_path / "f")
    out = res.pack_root / "output"
    assert {p.name for p in (out / "data").iterdir()} == {"csv", "json", "xlsx", "xml"}
    assert {p.name for p in (out / "clean/data").iterdir()} == {"csv", "json", "xml"}
    dirty = json.loads((out / "data/json/signups.json").read_text())
    clean = json.loads((out / "clean/data/json/signups.json").read_text())
    changed = [i for i, (a, b) in enumerate(zip(clean, dirty)) if a != b]
    assert len(changed) == res.ledger_rows == 21                     # 14 defects + 7 boundary values, one row each
    ledger = list(csv.DictReader(open(out / "anomaly_ledger.csv", encoding="utf-8")))
    assert sorted(int(r["record_position"]) - 1 for r in ledger) == changed


# ---------------------------------------------------------------- generator rule order

ORDER = {"schema_id": "o", "schema_version": "1", "relationships": [], "entities": [{
    "name": "t", "primary_key": ["id"], "fields": [
        {"name": "id", "type": "uuid", "required": True},
        {"name": "status", "type": "category", "required": True, "enum": ["OPEN", "DONE"]},
        {"name": "done_at", "type": "timestamp"},
        {"name": "sent_at", "type": "timestamp", "required": True, "min": "2026-01-01T00:00:00Z",
         "max": "2026-12-31T23:59:59Z"},
        {"name": "due_on", "type": "date", "required": True, "min": "2026-03-01", "max": "2026-06-30"}]}],
    "rules": [  # listed in the worst order on purpose
        {"rule_id": "R1", "entity": "t", "type": "compare", "left": "done_at", "operator": ">=", "right": "sent_at"},
        {"rule_id": "R2", "entity": "t", "type": "compare", "left": "sent_at", "operator": "<=", "right": "due_on"},
        {"rule_id": "R3", "entity": "t", "type": "status_dependent", "field": "status",
         "cases": [{"in": ["DONE"], "required": ["done_at"]}, {"in": ["OPEN"], "empty": ["done_at"]}]}]}


def test_rule_order_presence_then_chained_compares():
    cfg = {"schema": {"path": "o"}, "seed": 4, "volume": {"t": 300}}
    rows = list(generate(ORDER, cfg, "t"))
    for r in ORDER["rules"]:
        assert all(rules.check(r, row) for row in rows), r["rule_id"]
    assert {row["status"] for row in rows} == {"OPEN", "DONE"}


def test_compare_cycle_keeps_schema_order_without_crashing():
    cyc = json.loads(json.dumps(ORDER))
    cyc["rules"] = [{"rule_id": "C1", "entity": "t", "type": "compare", "left": "sent_at", "operator": ">=", "right": "done_at"},
                    {"rule_id": "C2", "entity": "t", "type": "compare", "left": "done_at", "operator": ">=", "right": "sent_at"}]
    rows = list(generate(cyc, {"schema": {"path": "o"}, "seed": 1, "volume": {"t": 20}}, "t"))
    assert len(rows) == 20


@pytest.mark.parametrize("mode", ["etl", "pipeline", "api", "form"])
def test_big_sample_is_the_same_use_case_at_a_large_volume(mode):
    """samples/<mode>/config_big.json is written by scripts/make_big_samples.py; it keeps the schema and defect types."""
    small = json.loads((ROOT / "samples" / mode / ("config_defects.json" if mode == "etl" else "config.json")).read_text(encoding="utf-8"))
    big = json.loads((ROOT / "samples" / mode / "config_big.json").read_text(encoding="utf-8"))
    assert big["schema"] == small["schema"] and big["config_id"] == small["config_id"] + "-big"
    assert [d["defect_id"] for d in big["defects"]] == [d["defect_id"] for d in small["defects"]]
    assert big["seed"] != small["seed"]
    schema = json.loads((ROOT / big["schema"]["path"]).read_text(encoding="utf-8"))
    assert preflight(schema, big, plan=False)["problems"] == []
