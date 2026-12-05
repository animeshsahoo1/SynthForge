"""Gap D: constraint coverage and the check scorer ("test your tests")."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from synthforge.planner import default_stages
from synthforge.report.coverage import constraints, coverage, main as coverage_main, to_markdown
from synthforge.report.scorer import main as scorer_main, read_findings, score, to_markdown as score_md
from synthforge.runner import run
from synthforge.validate import validate

ROOT = Path(__file__).resolve().parents[3]

SCHEMA = {"schema_id": "c", "schema_version": "1", "entities": [
    {"name": "p", "primary_key": ["pid"], "fields": [
        {"name": "pid", "type": "string", "required": True, "unique": True, "pattern": "^P[0-9]{3}$"},
        {"name": "label", "type": "string", "max_length": 10}]},
    {"name": "c", "primary_key": ["cid", "line"], "fields": [
        {"name": "cid", "type": "uuid", "required": True},
        {"name": "line", "type": "integer", "required": True, "min": 1},
        {"name": "pid", "type": "string", "required": True},
        {"name": "tags", "type": "array", "max_items": 2, "items": {"type": "category", "enum": ["A", "B"]}},
        {"name": "addr", "type": "object", "fields": [{"name": "zip", "type": "string", "pattern": "^[0-9]{5}$"}]},
        {"name": "start", "type": "date"}, {"name": "end", "type": "date"}]}],
    "relationships": [{"relationship_id": "R1", "parent": "p", "parent_key": ["pid"], "child": "c",
                       "child_key": ["pid"], "cardinality": "one_to_many"}],
    "rules": [{"rule_id": "Q1", "entity": "c", "type": "compare", "left": "end", "operator": ">=", "right": "start"}]}


def keyed():
    return {(c["entity"], c["field"], c["check"]) for c in constraints(SCHEMA)}


def test_constraints_list_everything_the_schema_promises():
    k = keyed()
    assert ("p", "pid", "primary_key_unique") in k and ("p", "", "duplicate_record") in k
    assert ("p", "pid", "unique") not in k                      # a single-column key: no second unique line
    assert ("p", "pid", "pattern") in k and ("p", "label", "length") in k and ("p", "label", "required") not in k
    assert ("c", "cid/line", "primary_key_unique") in k and ("c", "line", "range") in k
    assert ("c", "tags", "array_size") in k and ("c", "tags", "enum") in k
    assert ("c", "addr.zip", "pattern") in k and ("c", "addr", "type") in k
    assert ("c", "pid", "referential_integrity") in k and ("c", "end", "rule:Q1") in k
    assert len(k) == len(constraints(SCHEMA))


def L(entity, field, check, did="X", cls="bad"):
    return {"entity": entity, "field": field, "expected_check": check, "defect_id": did, "case_class": cls}


def test_coverage_counts_and_matching():
    ledger = [L("p", "pid", "pattern", "ILLEGAL_CHARACTERS"), L("p", "pid", "pattern", "ILLEGAL_CHARACTERS"),
              L("c", "pid", "referential_integrity", "BROKEN_FOREIGN_KEY"),
              L("c", "start", "rule:Q1", "INCONSISTENT_FIELD_COMBINATION"),
              L("c", "cid", "primary_key_unique", "DUPLICATE_KEY"),
              L("c", "", "duplicate_record", "DUPLICATE_RECORD"),
              L("c", "tags", "range (array_size for arrays)", "OUT_OF_RANGE"),
              L("c", "addr.zip", "pattern", "WHITESPACE_PADDING"),
              L("c", "line", "outlier", "VALUE_OUTLIER", "anomaly"), L("c", "line", "none", "BOUNDARY", "boundary_valid"),
              L("p", "label", "pattern", "X")]                          # no such constraint: shown apart
    rep = coverage(SCHEMA, ledger)
    lines = {(c["entity"], c["field"], c["check"]): c for c in rep["lines"]}
    assert lines[("p", "pid", "pattern")]["tested_by"] == 2
    assert lines[("c", "pid", "referential_integrity")]["defects"] == ["BROKEN_FOREIGN_KEY"]
    assert lines[("c", "end", "rule:Q1")]["tested_by"] == 1          # a rule is matched whichever field changed
    assert lines[("c", "cid/line", "primary_key_unique")]["tested_by"] == 1
    assert lines[("c", "", "duplicate_record")]["tested_by"] == 1
    assert lines[("c", "addr.zip", "pattern")]["tested_by"] == 1
    assert lines[("c", "tags", "array_size")]["tested_by"] == 0      # the catalog's "range (array_size...)" is range
    assert rep["ledger_rows_outside_constraints"] == {"outlier": 1, "pattern": 1, "range (array_size for arrays)": 1}
    assert rep["tested"] == 6 and rep["constraints"] == len(constraints(SCHEMA))
    assert rep["coverage_pct"] == round(100 * 6 / rep["constraints"], 1)
    assert {"entity": "p", "field": "label", "check": "length", "source": "length 0..10"} in rep["untested"]
    md = to_markdown(rep)
    assert f"**6 of {rep['constraints']} constraints tested" in md and "| c | end | rule:Q1 |" in md


def test_coverage_of_empty_ledger_and_empty_schema():
    assert coverage(SCHEMA, [])["tested"] == 0
    assert coverage({"entities": []}, [])["coverage_pct"] == 100.0


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    cfg = json.loads((ROOT / "samples/etl/config_defects.json").read_text())
    schema = json.loads((ROOT / cfg["schema"]["path"]).read_text())
    cfg["outputs"]["formats"] = ["csv", "json"]
    res = run(schema, cfg, tmp_path_factory.mktemp("cov") / "p",
              default_stages(validate=lambda root: validate(root, schema, cfg)))
    return res, schema


def test_coverage_on_a_real_pack_and_cli(pack, tmp_path, capsys):
    res, schema = pack
    ledger = list(csv.DictReader(open(res.pack_root / "output/anomaly_ledger.csv", encoding="utf-8")))
    rep = coverage(schema, ledger)
    lines = {(c["entity"], c["field"], c["check"]): c["tested_by"] for c in rep["lines"]}
    for r in ("R02", "R03", "R04"):
        assert lines[("loans", next(c["field"] for c in rep["lines"] if c["check"] == f"rule:{r}"), f"rule:{r}")] >= 1
    assert 0 < rep["coverage_pct"] < 100
    assert coverage_main([str(res.pack_root), "--md", str(tmp_path / "cov.md")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["tested"] == rep["tested"] and (tmp_path / "cov.md").read_text().startswith("# Constraint coverage")


# ------------------------------------------------------------------ scorer

LEDGER = [
    {"ledger_id": "L1", "defect_id": "NULL_VALUE", "case_class": "bad", "entity": "p", "record_ref": "P001",
     "record_position": "1", "field": "label", "expected_check": "required"},
    {"ledger_id": "L2", "defect_id": "OUT_OF_RANGE", "case_class": "bad", "entity": "c", "record_ref": "u|1",
     "record_position": "4", "field": "line", "expected_check": "range"},
    {"ledger_id": "L3", "defect_id": "VALUE_OUTLIER", "case_class": "anomaly", "entity": "c", "record_ref": "u|2",
     "record_position": "5", "field": "line", "expected_check": "outlier"},
    {"ledger_id": "L4", "defect_id": "BOUNDARY_VALUE", "case_class": "boundary_valid", "entity": "c",
     "record_ref": "u|3", "record_position": "6", "field": "line", "expected_check": "none"},
]


def test_perfect_checks():
    found = [{"entity": "p", "record_ref": "P001", "field": "label", "check": "required"},
             {"entity": "c", "record_position": 4}, {"entity": "c", "record_ref": "u|2", "field": "line"}]
    s = score(LEDGER, found)
    assert (s["planted"], s["caught"], s["missed"], s["recall"], s["false_alarms"], s["precision"]) == (3, 3, 0, 1.0, 0, 1.0)
    assert s["by_defect_type"]["OUT_OF_RANGE"] == {"planted": 1, "caught": 1, "recall": 1.0}


def test_misses_false_alarms_boundary_wrong_field_and_wrong_check():
    found = [{"entity": "p", "record_ref": "P001", "check": "pattern"},          # caught, wrong check name
             {"entity": "c", "record_position": "4", "field": "cid"},            # wrong field: not a catch
             {"entity": "c", "record_ref": "u|3", "field": "line"},              # boundary row flagged
             {"entity": "p", "record_ref": "P999"},                               # clean row flagged
             {"entity": "p"}, {"record_ref": "P001"}]                              # unusable
    s = score(LEDGER, found)
    assert (s["caught"], s["missed"], s["recall"]) == (1, 2, round(1 / 3, 4))
    assert [m["ledger_id"] for m in s["missed_defects"]] == ["L2", "L3"]
    assert len(s["flagged_valid_boundary_rows"]) == 1 and len(s["flagged_clean_rows"]) == 2
    assert s["false_alarms"] == 3 and s["precision"] == 0.25 and len(s["unusable_findings"]) == 2
    assert s["wrong_check_name"] == [{"ledger_id": "L1", "expected": "required", "reported": "pattern"}]
    md = score_md(s)
    assert "caught **1**, missed **2**" in md and "| L2 | OUT_OF_RANGE |" in md


def test_nested_field_and_no_findings():
    ledger = [{**LEDGER[0], "field": "addr.zip"}]
    assert score(ledger, [{"entity": "p", "record_ref": "P001", "field": "addr"}])["caught"] == 1
    assert score(ledger, [{"entity": "p", "record_ref": "P001", "field": "addr.zip.x"}])["caught"] == 1
    s = score(LEDGER, [])
    assert s["recall"] == 0 and s["precision"] == 1.0 and s["missed"] == 3
    assert score([], [])["recall"] == 1.0


def test_our_validator_scores_perfectly_on_its_own_pack(pack, tmp_path, capsys):
    """Score the validator's findings as if they were a user's checks: every planted defect, no false alarm
    apart from the anomalies it flags beyond the ledger (reported by the quality report as unexplained)."""
    res, _ = pack
    report = json.loads((res.pack_root / "output/quality_report.json").read_text())
    ledger = list(csv.DictReader(open(res.pack_root / "output/anomaly_ledger.csv", encoding="utf-8")))
    s = score(ledger, report["findings"])
    assert s["missed"] == report["summary"]["missed_defects"] == 0
    assert s["false_alarms"] == len(report["unexplained_findings"])
    f = tmp_path / "f.json"
    f.write_text(json.dumps({"findings": report["findings"]}))
    code = scorer_main([str(res.pack_root), str(f), "--md", str(tmp_path / "s.md")])
    assert code == (0 if s["false_alarms"] == 0 else 1)
    assert json.loads(capsys.readouterr().out)["caught"] == s["caught"]


def test_finding_file_formats(tmp_path):
    rows = [{"entity": "p", "record_ref": "P001"}]
    (tmp_path / "a.json").write_text(json.dumps(rows))
    (tmp_path / "b.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n\n")
    (tmp_path / "c.csv").write_text("﻿entity,record_ref,field\np,P001,\n")
    for name in ("a.json", "b.jsonl", "c.csv"):
        assert score(LEDGER, read_findings(tmp_path / name))["caught"] == 1, name
