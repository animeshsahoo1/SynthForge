"""API and pipeline modes: tampering with the sample output must fail the run."""

import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge.validate import validate  # noqa: E402

ZIP = ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data.zip"
HOUR0 = "shipment_events/ingest_date=2026-11-24/hour=00/part-00000.jsonl"


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    target = tmp_path_factory.mktemp("modes")
    with zipfile.ZipFile(ZIP) as archive:
        archive.extractall(target)
    return target / "SynthForge_Sample_Data"


@pytest.fixture
def pack(samples, tmp_path):
    def load(name):
        source = next((samples / "03_sample_packs").glob(f"{name}_*"))
        out = tmp_path / "output"
        shutil.copytree(source / "output", out)
        (out / "manifest.json").unlink()  # tampering would otherwise trip the hashes
        config = json.loads((source / "input" / "generation_config.json").read_text())
        return out, samples / config["schema"]["path"], config

    return load


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def failed(report):
    assert report["summary"]["status"] == "FAIL"
    return " ".join(report["problems"])


def test_validating_twice_still_passes(samples, tmp_path):
    """Re-validating the same output (all sample packs) gives PASS again."""
    for name in ["P01", "P02", "P03", "P04", "P05"]:
        source = next((samples / "03_sample_packs").glob(f"{name}_*"))
        out = tmp_path / name / "output"
        shutil.copytree(source / "output", out)
        config = json.loads((source / "input" / "generation_config.json").read_text())
        arguments = (out, samples / config["schema"]["path"], config)
        validate(*arguments)
        assert validate(*arguments)["summary"]["status"] == "PASS", name


# API

@pytest.mark.parametrize("file, old, new, message", [
    ("responses.jsonl", '"status": 201', '"status": 422', "response status"),
    ("responses.jsonl", '"check": "length"', '"check": "enum"', "response errors"),
    ("responses.jsonl", '"customer_ref": "CUS-378551"', '"customer_ref": "CUS-000000"',
     "does not echo"),
    ("responses.jsonl", '"status": "CONFIRMED"', '"status": "NOPE"', "201 body fails"),
    ("batch_response.json", "207", "200", "batch status"),
    ("batch_response.json", '"index": 7', '"index": 70', "one to one"),
    ("expected_validation_outcomes.csv", "notes:length", "notes:enum", "disagrees"),
    ("requests.jsonl", '"case_class": "valid"', '"case_class": "invalid"', "marked invalid"),
])
def test_api_disagreements_fail(pack, file, old, new, message):
    arguments = pack("P04")
    edit(arguments[0] / "data" / file, old, new)
    assert message in failed(validate(*arguments, write=False))


def test_api_unlisted_defect_is_unexplained(pack):
    arguments = pack("P04")
    edit(arguments[0] / "data" / "requests.jsonl", "CUS-378551", "BAD")
    report = validate(*arguments, write=False)
    assert [(f["record_ref"], f["check"]) for f in report["unexplained_findings"]] == [
        ("API-002", "pattern")]


@pytest.mark.parametrize("content", [None, "{broken", "[1]"])
def test_api_missing_or_broken_files_fail_cleanly(pack, content):
    arguments = pack("P04")
    for file in ["requests.jsonl", "responses.jsonl", "batch_request.json", "batch_response.json",
                 "response_contract_cases.jsonl", "expected_validation_outcomes.csv"]:
        path = arguments[0] / "data" / file
        original = path.read_bytes()
        if content is None:
            path.unlink()
        else:
            path.write_text(content)
        report = validate(*arguments, write=False)
        json.dumps(report)
        assert report["summary"]["status"] == "FAIL", file
        path.write_bytes(original)


# Pipeline

def test_pipeline_late_event_added(pack):
    arguments = pack("P03")
    path = arguments[0] / "data" / HOUR0
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    row = next(r for r in rows[1:] if r.get("event_type") != "LOST" and "shipment_id" in r)
    row["ingest_time"] = "2026-11-24T05:00:00Z"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    report = validate(*arguments, write=False)
    assert (row["event_id"], "late_arrival") in {
        (f["record_ref"], f["check"]) for f in report["unexplained_findings"]}


@pytest.mark.parametrize("old, new, message", [
    ('"record_count": 44', '"record_count": 45', "log says"),
    ("hour=00/part", "hour=99/part", "cannot read"),
])
def test_pipeline_checkpoint_log_problems(pack, old, new, message):
    arguments = pack("P03")
    edit(arguments[0] / "data" / "_checkpoints.jsonl", old, new)
    assert message in failed(validate(*arguments, write=False))


def test_pipeline_lost_last_batch_is_found(pack):
    arguments = pack("P03")
    log = arguments[0] / "data" / "_checkpoints.jsonl"
    lines = log.read_text().splitlines()
    log.write_text("\n".join(lines[:-1]) + "\n")
    (arguments[0] / "data" / json.loads(lines[-1])["file"]).unlink()
    report = validate(*arguments, write=False)
    assert ("CP-000112", "checkpoint_continuity") in {
        (f["record_ref"], f["check"]) for f in report["unexplained_findings"]}


def test_pipeline_without_drift_schema_still_reports_drift(pack):
    out, schema, config = pack("P03")
    report = validate(out, json.loads(schema.read_text()), config, write=False)
    drift = [f for f in report["findings"] if f["check"] == "schema_conformance"]
    assert len(drift) == 80


def test_pipeline_broken_log_fails_cleanly(pack):
    arguments = pack("P03")
    log = arguments[0] / "data" / "_checkpoints.jsonl"
    original = log.read_bytes()
    for content in [None, "", "{broken", "[1]\n", "{}\n"]:
        if content is None:
            log.unlink()
        else:
            log.write_text(content)
        report = validate(*arguments, write=False)
        json.dumps(report)
        assert report["summary"]["status"] == "FAIL", repr(content)
        log.write_bytes(original)


def test_pipeline_junk_values_never_crash(pack):
    arguments = pack("P03")
    path = arguments[0] / "data" / HOUR0
    original = path.read_text()
    for junk in [None, "x", 10 ** 30, []]:
        rows = [json.loads(line) for line in original.splitlines()]
        for index, row in enumerate(rows):
            keys = list(row)
            row[keys[index % len(keys)]] = junk
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        json.dumps(validate(*arguments, write=False))
