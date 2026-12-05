"""Runner for API mode and pipeline mode: the same pack (inputs, data, ledger, manifest, ZIP) as dataset mode.

``run(schema, config, out_dir)`` calls these when ``config["mode"]`` is ``"api"`` or ``"pipeline"``.

API mode (output/data/): requests.jsonl, responses.jsonl, expected_validation_outcomes.csv, batch_request.json,
batch_response.json, response_contract_cases.jsonl. Module 1 makes the clean bodies, module 2 plants the defects, and
this file builds what a server would answer: ``201`` echoing the request, ``422`` listing the errors the ledger planted,
and ``207`` for a batch.

Pipeline mode (output/data/): ``<stream>/ingest_date=.../hour=../part-00000.jsonl`` in arrival order and
``_checkpoints.jsonl``. A missing batch has no file and no checkpoint line.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from typing import Callable, Mapping

from synthforge.generate import ConfigError, generate
from synthforge.pack import PackLayout, build_manifest, expected_quality, write_ledger, write_manifest, write_zip
from synthforge.writers.modes import _jsonl, write_api_batch, write_api_cases, write_contract_cases

HEADERS = {"Content-Type": "application/json"}


def _finish(layout, schema, config, files, counts, ledger, applied, skipped, validate, make_zip, note):
    from . import RunResult  # imported here: the runner imports this module

    files.append(write_ledger(layout.ledger_path, ledger, pack_id=str(config.get("config_id", ""))))
    manifest = build_manifest(layout=layout, schema=schema, config=config, files=files, record_counts=counts,
                              applied_rules=applied, expected_quality=expected_quality(ledger, counts))
    write_manifest(layout.manifest_path, manifest)
    if validate is not None:
        note("validating")
        results = validate(layout.root)
        if results is not None:
            manifest["results"] = results
            write_manifest(layout.manifest_path, manifest)
    zip_path = write_zip(layout.root, layout.root.parent / f"{layout.root.name}.zip") if make_zip else None
    return RunResult(layout.root, manifest, files, len(ledger), skipped, zip_path)


def _applied_rules(config: Mapping, ledger: list) -> list:
    """One entry per defect rule of the config: what it was, and how many rows it altered."""
    made = Counter(entry["config_rule_id"] for entry in ledger)
    kind = {entry["config_rule_id"]: entry.get("case_class") or "bad" for entry in ledger}
    entity = (ledger[0]["entity"] if ledger else None)
    out = []
    for d in config.get("defects", []):
        target = dict(d.get("target") or {})
        name = target.pop("entity", entity)
        actual = made.get(d.get("id"), 0)
        batch = any(k in target for k in ("batch", "from_batch", "from_batches"))
        how = "count" if "count" in d else (f"batch target {target}" if batch else "rule")
        out.append({"id": d.get("id"), "defect_id": d.get("defect_id"), "entity": name,
                    "class": kind.get(d.get("id"), "bad"),
                    "requested_rows": d["count"] if isinstance(d.get("count"), int) else actual,
                    "actual_rows": actual, "how": how})
    return out


# ---------------------------------------------------------------- API mode

def _split_endpoint(text: str, fallback: str = "") -> tuple[str, str]:
    parts = (text or fallback).split(None, 1)
    return (parts[0].upper(), parts[1]) if len(parts) == 2 else ("POST", parts[0] if parts else "")


def _errors(case: Mapping, schema: Mapping) -> list[dict]:
    """The 422 error list for a case, from the errors the ledger planted (``path:check`` or ``path:rule:Rxx``)."""
    rules = {r.get("rule_id"): r.get("description") or r.get("message") for r in schema.get("rules", [])}
    out = []
    for item in filter(None, str(case["expected_errors"]).split(";")):
        path, check, *rest = item.split(":", 2)
        error = {"path": path, "check": check}
        if rest:
            error["rule_id"] = rest[0]
        error["message"] = rules.get(rest[0]) if rest and rules.get(rest[0]) else f"{check} check failed on {path}"
        out.append(error)
    return out


def _success_bodies(schema, config, entity: str, how_many: int) -> list[dict]:
    """Clean bodies of the success response (201), one per valid request, from their own seeded stream."""
    if how_many <= 0:
        return []
    names = [e["name"] for e in schema["entities"]]
    volume = {n: (how_many if n == entity else 0) for n in names}
    return list(generate(schema, dict(config, seed=f"{config.get('seed')}:responses", volume=volume), entity))


def _ok_response(request_body: Mapping, template: Mapping) -> dict:
    """A 201 body: the generated response, with the fields the request also has echoed back."""
    body = {k: v for k, v in template.items() if not k.startswith("_")}
    for name in body:
        if name in request_body and request_body[name] is not None:
            body[name] = request_body[name]
    return body


def run_api(schema, config, out_dir, stages, make_zip, note: Callable[[str], None]):
    from synthforge.planner import make_api_plan

    layout = PackLayout(Path(out_dir))
    layout.write_inputs(schema, config)
    note("planning")
    result = make_api_plan(schema, config)
    request_entity = next((c["entity"] for c in result.cases if c["case_id"].startswith(("API-", "BATCH-"))), None)
    request_entity = request_entity or schema["entities"][0]["name"]
    response_entity = next((c["entity"] for c in result.cases if c["case_id"].startswith("RSP-")),
                          schema["entities"][-1]["name"])

    api = config["api"]
    method, path = _split_endpoint(api.get("endpoint", ""))
    batch_method, batch_path = _split_endpoint((api.get("batch") or {}).get("endpoint", ""), f"{method} {path}")
    singles = [c for c in result.cases if c["case_id"].startswith("API-")]
    batch = [c for c in result.cases if c["case_id"].startswith("BATCH-")]
    contract = [c for c in result.cases if c["case_id"].startswith("RSP-")]

    def clean(body):
        return {k: v for k, v in body.items() if not k.startswith("_")}

    ok_cases = [c for c in singles + batch if c["expected_status"] == 201]
    templates = iter(_success_bodies(schema, config, response_entity, len(ok_cases)))
    ok_body = {c["case_id"]: _ok_response(c["body"], next(templates)) for c in ok_cases}

    note("writing api files")
    data_dir = layout.data_dir
    writer_cases = []
    for c in singles:
        status = c["expected_status"]
        body = {"errors": _errors(c, schema)} if status == 422 else ok_body[c["case_id"]]
        writer_cases.append({
            "case_id": c["case_id"], "case_class": c["case_class"], "endpoint": c["endpoint"],
            "request": {"method": method, "path": path, "headers": dict(HEADERS), "body": clean(c["body"])},
            "response": {"status": status, "headers": dict(HEADERS), "body": body},
            "expected_status": status, "expected_errors": c["expected_errors"], "config_rule_ids": c["config_rule_ids"]})
    extra = [{k: c[k] for k in ("case_id", "endpoint", "case_class", "expected_status", "expected_errors",
                                "config_rule_ids")} for c in batch + contract]
    files = write_api_cases(data_dir, writer_cases, extra_outcomes=extra)
    if batch:
        results = []
        for index, c in enumerate(batch):
            if c["expected_status"] == 422:
                results.append({"index": index, "status": 422, "errors": _errors(c, schema)})
                continue
            ident = next((f for f in schema_entity(schema, response_entity)["primary_key"] or []), None)
            created = ok_body[c["case_id"]]
            results.append({"index": index, "status": 201, **({ident: created[ident]} if ident in created else {})})
        files += write_api_batch(
            data_dir,
            {"method": batch_method, "path": batch_path, "headers": dict(HEADERS),
             "body": {"items": [clean(c["body"]) for c in batch]}},
            {"status": 207, "headers": dict(HEADERS), "body": {"results": results}})
    if contract:
        files.append(write_contract_cases(data_dir, [
            {"case_id": c["case_id"], "case_class": c["case_class"],
             "response": {"status": 201, "headers": dict(HEADERS), "body": clean(c["body"])}} for c in contract]))

    ledger = [entry.as_record() for entry in result.ledger]
    counts = {request_entity: len(singles) + len(batch), response_entity: len(contract)}
    return _finish(layout, schema, config, files, counts, ledger, _applied_rules(config, ledger), [],
                   stages.validate, make_zip, note)


def schema_entity(schema: Mapping, name: str) -> dict:
    entity = next(e for e in schema["entities"] if e["name"] == name)
    return {"primary_key": entity.get("primary_key") or []}


# ---------------------------------------------------------------- pipeline mode

def _drift_schema(config: Mapping) -> dict | None:
    """The schema events drift to, when a SCHEMA_DRIFT rule names a file (looked up from here and the sample folders)."""
    for rule in config.get("defects", []):
        name = (rule.get("params") or {}).get("to_schema")
        if rule.get("defect_id") != "SCHEMA_DRIFT" or not name:
            continue
        roots = [Path.cwd()] + [Path(p) for p in (os.environ.get("SYNTHFORGE_SAMPLES"), os.environ.get("SYNTHFORGE_SAMPLE_DIR")) if p]
        for root in roots:
            if (root / name).is_file():
                return json.loads((root / name).read_text(encoding="utf-8"))
        raise ConfigError([f"defects.{rule.get('id')}: schema file {name!r} was not found; pass drift_schema to run()"])
    return None


def run_pipeline(schema, config, out_dir, stages, make_zip, note: Callable[[str], None], drift_schema=None):
    from synthforge.planner import make_pipeline_plan

    layout = PackLayout(Path(out_dir))
    layout.write_inputs(schema, config)
    note("planning")
    result = make_pipeline_plan(schema, config, drift_schema if drift_schema is not None else _drift_schema(config))

    note("writing partitions")
    files, total = [], 0
    stream = result.checkpoints[0]["stream"] if result.checkpoints else config.get("pipeline", {}).get("stream", "stream")
    for rel, rows in result.partitions.items():
        info = _jsonl(layout.data_dir / rel, rows)  # already in arrival order: written as the engine left them
        info["entity"] = stream
        files.append(info)
        total += info["records"]
    files.append(_jsonl(layout.data_dir / "_checkpoints.jsonl", result.checkpoints))

    ledger = [entry.as_record() for entry in result.ledger]
    entity = next((e["name"] for e in schema["entities"] if e.get("stream")), stream)
    return _finish(layout, schema, config, files, {entity: total}, ledger, _applied_rules(config, ledger), [],
                   stages.validate, make_zip, note)
