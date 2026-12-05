"""API-mode and pipeline-mode files, in the organisers' sample layout (P04, P03).

API (output/data/):
  requests.jsonl                   {"case_id", "case_class", "request": {method, path, headers, body}}
  responses.jsonl                  {"case_id", "response": {status, headers, body}}
  expected_validation_outcomes.csv case_id,endpoint,case_class,expected_status,expected_errors,config_rule_ids
  batch_request.json / batch_response.json   (2-space indent)
  response_contract_cases.jsonl    {"case_id", "case_class", "response": {...}}

Pipeline (output/data/):
  <stream>/ingest_date=YYYY-MM-DD/hour=HH/part-00000.jsonl   rows in arrival (ingest_time) order
  _checkpoints.jsonl               one line per delivered batch; a missing batch has no file and no line

Cases and batches are built by modules 1 and 2; these functions only write them.
A request body given as a string (MALFORMED_JSON) is written as that string.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable, Mapping

from .base import FileInfo, HashingSink
from .render import to_json

OUTCOME_COLUMNS = ["case_id", "endpoint", "case_class", "expected_status", "expected_errors", "config_rule_ids"]


def _jsonl(path: Path, lines: Iterable[Mapping[str, Any]], fmt: str = "jsonl") -> FileInfo:
    n = 0
    with HashingSink(path) as sink:
        for obj in lines:
            sink.write(to_json(obj) + "\n")
            n += 1
        digest = sink.close()
    return FileInfo(path=str(path), format=fmt, entity=None, records=n, bytes=sink.bytes, sha256=digest)


def _json_doc(path: Path, obj: Any, records: int) -> FileInfo:
    with HashingSink(path) as sink:
        sink.write(to_json(obj, indent=2) + "\n")
        digest = sink.close()
    return FileInfo(path=str(path), format="json", entity=None, records=records, bytes=sink.bytes, sha256=digest)


def _join(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "|".join(str(v) for v in value)
    return str(value)


def write_api_cases(data_dir: Path, cases: Iterable[Mapping[str, Any]],
                    extra_outcomes: Iterable[Mapping[str, Any]] = ()) -> list[FileInfo]:
    """cases: dicts with case_id, case_class, request, response, endpoint, expected_status,
    expected_errors (list or str), config_rule_ids (list or str). Streams once.
    extra_outcomes: further outcome rows (batch items such as 'BATCH-01#2', contract cases),
    appended to expected_validation_outcomes.csv after the request cases, as in the samples."""
    data_dir = Path(data_dir)
    req = HashingSink(data_dir / "requests.jsonl")
    rsp = HashingSink(data_dir / "responses.jsonl")
    out = HashingSink(data_dir / "expected_validation_outcomes.csv")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(OUTCOME_COLUMNS)
    n = 0
    try:
        for c in cases:
            req.write(to_json({"case_id": c["case_id"], "case_class": c["case_class"], "request": c["request"]}) + "\n")
            if c.get("response") is not None:
                rsp.write(to_json({"case_id": c["case_id"], "response": c["response"]}) + "\n")
            request = c.get("request") or {}
            endpoint = c.get("endpoint") or f"{request.get('method', '')} {request.get('path', '')}".strip()
            w.writerow([c["case_id"], endpoint, c["case_class"], _join(c.get("expected_status")),
                        _join(c.get("expected_errors")), _join(c.get("config_rule_ids"))])
            n += 1
        for o in extra_outcomes:
            w.writerow([o["case_id"], o.get("endpoint", ""), o.get("case_class", ""),
                        _join(o.get("expected_status")), _join(o.get("expected_errors")),
                        _join(o.get("config_rule_ids"))])
    finally:
        digests = [s.close() for s in (req, rsp, out)]
    names = ["requests.jsonl", "responses.jsonl", "expected_validation_outcomes.csv"]
    fmts = ["jsonl", "jsonl", "csv"]
    return [FileInfo(path=str(data_dir / name), format=fmt, entity=None, records=n, bytes=s.bytes, sha256=d)
            for name, fmt, s, d in zip(names, fmts, (req, rsp, out), digests)]


def write_api_batch(data_dir: Path, batch_request: Mapping[str, Any],
                    batch_response: Mapping[str, Any] | None = None, suffix: str = "") -> list[FileInfo]:
    """batch_request.json and batch_response.json; ``suffix`` names further batches (``_oversize``)."""
    data_dir = Path(data_dir)
    items = len(((batch_request.get("body") or {}).get("items")) or [])
    files = [_json_doc(data_dir / f"batch_request{suffix}.json", batch_request, items)]
    if batch_response is not None:
        files.append(_json_doc(data_dir / f"batch_response{suffix}.json", batch_response, items))
    return files


def write_contract_cases(data_dir: Path, cases: Iterable[Mapping[str, Any]]) -> FileInfo:
    return _jsonl(Path(data_dir) / "response_contract_cases.jsonl", cases)


def partition_path(stream: str, ingest_date: str, hour: int, part: int = 0) -> str:
    return f"{stream}/ingest_date={ingest_date}/hour={hour:02d}/part-{part:05d}.jsonl"


def write_pipeline(data_dir: Path, stream: str, batches: Iterable[Mapping[str, Any]],
                   arrival_field: str = "ingest_time") -> list[FileInfo]:
    """batches: dicts with checkpoint_id, window_start, window_end (text), ingest_date ('YYYY-MM-DD'),
    hour (int), rows (iterable), optional declared_count (to plant CHECKPOINT_COUNT_MISMATCH),
    optional skip_checkpoint (True: file written but no log line). Rows are sorted by arrival time."""
    data_dir = Path(data_dir)
    files: list[FileInfo] = []
    log_lines: list[dict] = []
    for b in batches:
        rows = list(b["rows"])          # one hourly batch at a time
        if rows and all(isinstance(r, Mapping) and arrival_field in r for r in rows):
            rows.sort(key=lambda r: str(r[arrival_field]))
        rel = partition_path(stream, b["ingest_date"], int(b["hour"]))
        info = _jsonl(data_dir / rel, rows)
        info["entity"] = stream
        files.append(info)
        if not b.get("skip_checkpoint"):
            log_lines.append({"checkpoint_id": b["checkpoint_id"], "stream": stream,
                              "window_start": b["window_start"], "window_end": b["window_end"],
                              "record_count": b.get("declared_count", len(rows)), "file": rel})
    files.append(_jsonl(data_dir / "_checkpoints.jsonl", log_lines))
    return files
