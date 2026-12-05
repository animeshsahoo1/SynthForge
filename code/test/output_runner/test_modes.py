"""Module 3 API and pipeline file writers: sample-pack layout and planted delivery defects."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from synthforge.writers.modes import write_api_batch, write_api_cases, write_contract_cases, write_pipeline

CASES = [
    {"case_id": "API-001", "case_class": "invalid",
     "request": {"method": "POST", "path": "/v1/bookings", "headers": {"Content-Type": "application/json"},
                 "body": {"adults": 9}},
     "response": {"status": 422, "headers": {"Content-Type": "application/json"},
                  "body": {"errors": [{"path": "adults", "check": "range"}]}},
     "expected_status": 422, "expected_errors": ["adults:range"], "config_rule_ids": ["D01"]},
    {"case_id": "API-002", "case_class": "invalid",
     "request": {"method": "POST", "path": "/v1/bookings", "headers": {"Content-Type": "application/json"},
                 "body": "{\"adults\": 2,"},                      # MALFORMED_JSON kept as raw text
     "response": {"status": 400, "headers": {}, "body": {}}, "expected_status": 400,
     "expected_errors": "body:parse", "config_rule_ids": "A01"},
]


def test_api_files(tmp_path: Path):
    files = write_api_cases(tmp_path, CASES)
    assert [Path(f["path"]).name for f in files] == ["requests.jsonl", "responses.jsonl",
                                                     "expected_validation_outcomes.csv"]
    first = (tmp_path / "requests.jsonl").read_text().splitlines()[0]
    assert first.startswith('{"case_id": "API-001", "case_class": "invalid", "request": {"method": "POST"')
    assert json.loads((tmp_path / "requests.jsonl").read_text().splitlines()[1])["request"]["body"] == '{"adults": 2,'
    rows = list(csv.reader(open(tmp_path / "expected_validation_outcomes.csv")))
    assert rows[0] == ["case_id", "endpoint", "case_class", "expected_status", "expected_errors", "config_rule_ids"]
    assert rows[1] == ["API-001", "POST /v1/bookings", "invalid", "422", "adults:range", "D01"]


def test_batch_and_contract(tmp_path: Path):
    files = write_api_batch(tmp_path, {"method": "POST", "path": "/v1/bookings:batch",
                                       "body": {"items": [{"a": 1}, {"a": 2}]}}, {"status": 207})
    assert files[0]["records"] == 2 and (tmp_path / "batch_response.json").read_text().startswith("{\n  ")
    assert write_contract_cases(tmp_path, [{"case_id": "RSP-001", "case_class": "valid",
                                            "response": {"status": 201}}])["records"] == 1


def test_pipeline_partitions_and_checkpoints(tmp_path: Path):
    def batch(n, rows, **extra):
        return dict({"checkpoint_id": f"CP-{100 + n:06d}", "window_start": f"2026-11-24T{n:02d}:00:00Z",
                     "window_end": f"2026-11-24T{n + 1:02d}:00:00Z", "ingest_date": "2026-11-24",
                     "hour": n, "rows": rows}, **extra)
    batches = [
        batch(0, [{"id": "b", "ingest_time": "2026-11-24T00:40:00Z"},
                  {"id": "a", "ingest_time": "2026-11-24T00:10:00Z"}]),
        # batch 1 missing on purpose (MISSING_BATCH): no file, no checkpoint line
        batch(2, [{"id": "c", "ingest_time": "2026-11-24T02:05:00Z"}], declared_count=5),
    ]
    files = write_pipeline(tmp_path, "meter_readings", batches)
    p0 = tmp_path / "meter_readings/ingest_date=2026-11-24/hour=00/part-00000.jsonl"
    assert [json.loads(line)["id"] for line in p0.read_text().splitlines()] == ["a", "b"]   # arrival order
    assert not (tmp_path / "meter_readings/ingest_date=2026-11-24/hour=01").exists()
    log = [json.loads(line) for line in (tmp_path / "_checkpoints.jsonl").read_text().splitlines()]
    assert [c["checkpoint_id"] for c in log] == ["CP-000100", "CP-000102"]
    assert log[1]["record_count"] == 5 and log[0]["file"].endswith("hour=00/part-00000.jsonl")
    assert files[-1]["records"] == 2
