"""Adversarial cases: false passes, false findings and crashes."""

import copy
import json
import random
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge import rules  # noqa: E402
from synthforge.validate import validate  # noqa: E402
from synthforge.validate.checks import validate_records  # noqa: E402

SCHEMA = {"schema_id": "s", "entities": [
    {"name": "a", "primary_key": ["id"], "fields": [
        {"name": "id", "type": "integer", "required": True},
        {"name": "note", "type": "string"}]},
    {"name": "b", "primary_key": ["id"], "fields": [
        {"name": "id", "type": "integer", "required": True}]},
]}
HEADER = "entity,record_ref,field,expected_check,defect_id\n"
GOOD = {"a.json": '[{"id": 1, "note": "x"}]', "b.json": '[{"id": 1}]'}


def output(root, files, ledger=None, manifest=None):
    for name, text in files.items():
        folder, filename = name.split("/") if "/" in name else ("json", name)
        (root / "data" / folder).mkdir(parents=True, exist_ok=True)
        (root / "data" / folder / filename).write_text(text, encoding="utf-8")
    if ledger is not None:
        (root / "anomaly_ledger.csv").write_text(ledger, encoding="utf-8")
    if manifest is not None:
        (root / "manifest.json").write_text(manifest, encoding="utf-8")
    report = validate(root, SCHEMA, write=False)
    json.dumps(report)
    return report


def status(report):
    return report["summary"]["status"]


def test_baseline_passes(tmp_path):
    assert status(output(tmp_path, GOOD)) == "PASS"


# False passes

def test_missing_entity_file_fails(tmp_path):
    assert status(output(tmp_path, {"a.json": GOOD["a.json"]})) == "FAIL"


def test_csv_missing_header_or_column_fails(tmp_path):
    for i, text in enumerate(["", "id\n1\n"]):
        root = tmp_path / str(i)
        assert status(output(root, {"csv/a.csv": text, "csv/b.csv": "id\n1\n"})) == "FAIL", text


def test_formats_with_different_valid_values_fail(tmp_path):
    files = {**GOOD, "csv/a.csv": "id,note\n1,DIFFERENT\n", "csv/b.csv": "id\n1\n"}
    assert status(output(tmp_path, files)) == "FAIL"


def test_unknown_format_folder_is_reported(tmp_path):
    assert status(output(tmp_path, {**GOOD, "yaml/a.yaml": "x"})) == "FAIL"


def test_finding_on_the_wrong_field_is_not_explained(tmp_path):
    files = {**GOOD, "a.json": '[{"id": 1, "note": 5}]'}
    report = output(tmp_path, files, HEADER + "a,1,id,type,INVALID_TYPE\n")
    assert len(report["missed_defects"]) == 1
    assert len(report["unexplained_findings"]) == 1


# Crashes

def test_broken_ledger_rows_do_not_crash(tmp_path):
    for i, ledger in enumerate([HEADER + "a,1\n", HEADER + "a\n", "", HEADER + ",,,,\n"]):
        output(tmp_path / str(i), GOOD, ledger)


@pytest.mark.parametrize("manifest", ["{broken", "[]", '{"outputs": [{}]}'])
def test_broken_manifest_fails_cleanly(tmp_path, manifest):
    assert status(output(tmp_path, GOOD, manifest=manifest)) == "FAIL"


@pytest.mark.parametrize("rule", [
    {"type": "derived_sum", "target": "id", "relationship": "NOPE", "child_field": "id"},
    {"type": "compare", "left": "id", "operator": "~", "right": "id"},
    {},
])
def test_broken_rule_definition_fails_cleanly(tmp_path, rule):
    schema = {**SCHEMA, "rules": [{"rule_id": "R9", "entity": "a", **rule}]}
    for name, text in GOOD.items():
        (tmp_path / "data" / "json").mkdir(parents=True, exist_ok=True)
        (tmp_path / "data" / "json" / name).write_text(text)
    report = validate(tmp_path, schema, write=False)
    assert status(report) == "FAIL"
    assert any("R9" in problem for problem in report["problems"])


# False findings

def test_utf8_bom_is_accepted(tmp_path):
    files = {"csv/a.csv": "﻿id,note\n1,x\n", "csv/b.csv": "﻿id\n1\n"}
    assert status(output(tmp_path, files)) == "PASS"


def test_non_string_enum_in_text_formats():
    cases = [("integer", "1", [1]), ("boolean", "true", [True]), ("decimal", "1.50", [1.5])]
    for kind, value, enum in cases:
        schema = {"entities": [{"name": "a", "fields": [
            {"name": "f", "type": kind, "enum": enum}]}]}
        assert validate_records(schema, {"a": [{"f": value}]}, False) == [], kind


# Rules

def test_compare_text_values():
    rule = {"type": "compare", "left": "a", "operator": "==", "right": "b"}
    assert rules.check(rule, {"a": "x", "b": "x"})
    assert not rules.check(rule, {"a": "x", "b": "y"})


def test_violate_at_calendar_limits_returns_none():
    for operator, other in [(">=", "0001-01-01"), ("<=", "9999-12-31")]:
        rule = {"type": "compare", "left": "a", "operator": operator, "right": "b"}
        assert rules.violate(rule, {"a": other, "b": other}) is None, operator


# Random corruption of the real samples

JUNK = [None, "", " ", "x", "-1", "NaN", "Infinity", "2026-02-30", "9" * 60, 0, -1, 10 ** 40,
        1.5, True, [], ["x"], [None], {}, {"x": 1}, "\u0000", "a|b", "😀"]


def test_random_corruption_never_crashes(tmp_path):
    zip_path = ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data.zip"
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(tmp_path)
    base = tmp_path / "SynthForge_Sample_Data"
    cases = [("relational_etl/retail_orders", "P02"), ("web_form/event_registration", "P05")]
    rng = random.Random(38)
    for schema_name, pack in cases:
        schema = json.loads((base / "01_schemas" / f"{schema_name}.canonical.json").read_text())
        folder = next((base / "03_sample_packs").glob(f"{pack}_*")) / "output" / "data" / "json"
        data = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")}
        outlier = [{"check": "outlier", "entity": e, "field": f["name"]}
                   for e in data for x in schema["entities"] if x["name"] == e
                   for f in x["fields"]]
        for round_number in range(300):
            changed = copy.deepcopy(data)
            for _ in range(15):
                records = changed[rng.choice(list(changed))]
                record = rng.choice(records)
                field = rng.choice(list(record) + ["surprise"])
                record[field] = copy.deepcopy(rng.choice(JUNK))
            validate_records(schema, changed, round_number % 2 == 0, outlier)
