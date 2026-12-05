"""What a finished run shows in the UI: files, data tables with flagged cells, the ledger, the report."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping

from .jobs import Job
from .tables import build_table

TEXT = {".csv": "text/csv", ".json": "application/json", ".jsonl": "application/x-ndjson", ".md": "text/markdown",
        ".sql": "application/sql", ".xml": "application/xml", ".txt": "text/plain"}


def output_dir(job: Job) -> Path:
    return job.pack / "output"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_ledger(job: Job) -> list[dict]:
    path = output_dir(job) / "anomaly_ledger.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def file_table(job: Job) -> dict[str, dict]:
    """fileId -> {path, name, kind, format, entity, records, bytes, sha256} for every file the user can download."""
    out_dir, manifest = output_dir(job), _read_json(output_dir(job) / "manifest.json")
    files: dict[str, dict] = {}
    for o in manifest.get("outputs", []):
        rel = Path(o["path"])
        kind = "ledger" if rel.name == "anomaly_ledger.csv" else "data"
        shown = rel.relative_to("output/data").as_posix() if rel.name.startswith("part-") else rel.name  # which batch
        files[o["file_id"]] = {"path": job.pack / rel, "name": shown, "kind": kind, "format": o.get("format") or rel.suffix[1:],
                               "entity": o.get("entity"), "records": o.get("records"), "bytes": o.get("bytes"), "sha256": o.get("sha256")}
    for fid, rel, kind in (("manifest", "manifest.json", "manifest"), ("report", "quality_report.json", "report"),
                           ("report-md", "quality_report.md", "report")):
        if (out_dir / rel).is_file():
            files[fid] = {"path": out_dir / rel, "name": rel, "kind": kind, "format": rel.rsplit(".", 1)[1], "entity": None,
                          "records": None, "bytes": (out_dir / rel).stat().st_size, "sha256": None}
    for fid, rel in (("config", "input/generation_config.json"), ("schema", "input/schema.canonical.json")):
        p = job.pack / rel
        if p.is_file():
            files[fid] = {"path": p, "name": p.name, "kind": "config", "format": "json", "entity": None, "records": None,
                          "bytes": p.stat().st_size, "sha256": None}
    return files


def mime(path: Path) -> str:
    return TEXT.get(path.suffix.lower(), "application/octet-stream")


# ---- data tables ----------------------------------------------------------------------------------

def _rows_of(path: Path, fmt: str) -> list[dict]:
    if fmt == "csv":
        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    if fmt == "json":
        data = _read_json(path)
        return data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list)), [])
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def tables(job: Job, files: Mapping[str, dict], ledger: list[dict]) -> list[dict]:
    schema, mode = job.schema, job.config.get("mode", "dataset")
    out: list[dict] = []
    if mode == "api":
        return _api_tables(job, ledger)
    if mode == "pipeline":
        return _pipeline_tables(job, files, ledger)
    for entity in schema["entities"]:
        mine = {f["format"]: f for f in files.values() if f["kind"] == "data" and f["entity"] == entity["name"]}
        pick = next((mine[f] for f in ("csv", "json", "jsonl") if f in mine), None)
        if pick is None:
            continue
        table, _ = build_table(entity["name"], _rows_of(pick["path"], pick["format"]), ledger, entity.get("primary_key") or [])
        out.append(table)
    return out


def _api_tables(job: Job, ledger: list[dict]) -> list[dict]:
    data = output_dir(job) / "data"
    cases = _rows_of(data / "requests.jsonl", "jsonl") if (data / "requests.jsonl").is_file() else []
    status = {}
    if (data / "expected_validation_outcomes.csv").is_file():
        status = {r["case_id"]: r["expected_status"] for r in _rows_of(data / "expected_validation_outcomes.csv", "csv")}
    entity = job.schema["entities"][0]["name"]
    rows = []
    for c in cases:
        body = (c.get("request") or {}).get("body")
        rows.append(body if isinstance(body, Mapping) else {"body": str(body)})
    extra = [{"case_id": c["case_id"], "expected_status": status.get(c["case_id"], "")} for c in cases]
    table, _ = build_table(entity, rows, ledger, ["case_id"], extra=extra)
    return [table]


def _pipeline_tables(job: Job, files: Mapping[str, dict], ledger: list[dict]) -> list[dict]:
    parts = sorted((f for f in files.values() if f["kind"] == "data" and f["format"] == "jsonl" and Path(f["path"]).name.startswith("part-")),
                   key=lambda f: str(f["path"]))
    rows, extra = [], []
    for f in parts:
        for line in _rows_of(f["path"], "jsonl"):
            rows.append(line)
            extra.append({"batch": f["path"].parent.name})
    entity = next((e for e in job.schema["entities"] if e.get("stream")), job.schema["entities"][0])
    key = (entity.get("stream") or {}).get("event_key")
    table, _ = build_table(entity["name"], rows, ledger, [key] if key else [], extra=extra)
    return [table]


def results(job: Job) -> dict:
    files = file_table(job)
    ledger = read_ledger(job)
    manifest = _read_json(output_dir(job) / "manifest.json")
    report_path = output_dir(job) / "quality_report.json"
    report = _read_json(report_path) if report_path.is_file() else {}
    listing = [{"fileId": fid, "name": f["name"], "kind": f["kind"], "format": f["format"], "entity": f["entity"],
                "records": f["records"], "bytes": f["bytes"], "sha256": f["sha256"], "downloadable": True}
               for fid, f in files.items()]
    out = {"runId": job.id, "summary": report.get("summary"), "manifest": manifest, "files": listing,
            "tables": tables(job, files, ledger), "ledger": ledger, "inventory": manifest.get("outputs", []),
            }
    if job.zip.is_file():
        out["zipUrl"] = f"/api/runs/{job.id}/zip"
    return out
