"""Validate a written output folder: validate(out_dir, schema, config)."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from synthforge import rules as rule_functions
from synthforge.report import build_report, to_markdown

from .api import validate_api
from .checks import Finding, canonical_record, validate_records
from .pipeline import validate_pipeline
from .readers import FORMATS, TYPED_FORMATS, read_format
from .reconcile import expected_rows, load_ledger, reconcile

__all__ = ["Finding", "validate"]


def _load(source):
    if source is None or isinstance(source, dict):
        return source or {}
    return json.loads(Path(source).read_text(encoding="utf-8"))


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _signature(findings):
    return Counter((f.entity, f.record_position, f.check) for f in findings)


def _check_manifest(out_dir, manifest, data, problems):
    for entity, count in manifest.get("record_counts", {}).items():
        found = len(data.get(entity, []))
        if found != count:
            problems.append(f"{entity}: manifest says {count} records, files hold {found}")
    for item in manifest.get("outputs", []):
        relative = item["path"].removeprefix("output/")
        if relative.startswith("quality_report."):
            continue
        path = out_dir / relative
        if not path.is_file():
            problems.append(f"missing file listed in manifest: {relative}")
        elif item.get("sha256") and _sha256(path) != item["sha256"]:
            problems.append(f"hash differs from manifest: {relative}")


def _apply_manifest(path, out_dir, data, problems):
    """Check the files against the manifest; return it, or None if unusable."""
    if not path.is_file():
        return None
    try:
        manifest = _load(path)
        _check_manifest(out_dir, manifest, data, problems)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        problems.append(f"cannot use manifest.json: {type(error).__name__}: {error}")
        return None
    return manifest


def _compare_formats(entities, results, problems):
    primary = next(iter(results))
    data, findings = results[primary]
    for name, (other, other_findings) in list(results.items())[1:]:
        if {e: len(r) for e, r in other.items()} != {e: len(r) for e, r in data.items()}:
            problems.append(f"record counts differ between {primary} and {name}")
            continue
        if _signature(other_findings) != _signature(findings):
            only_a = _signature(findings) - _signature(other_findings)
            only_b = _signature(other_findings) - _signature(findings)
            sample = next(iter(list(only_a) + list(only_b)), None)
            hint = f" (e.g. {sample[0]} record {sample[1]} {sample[2]})" if sample else ""
            problems.append(f"findings differ between {primary} and {name}{hint}")
        for entity, records in data.items():
            if entity not in entities:
                continue
            fields = entities[entity]["fields"]
            diverging = None
            for i, (a, b) in enumerate(zip(records, other[entity]), 1):
                ca = canonical_record(fields, a)
                cb = canonical_record(fields, b)
                if ca != cb:
                    bad_field = next((f["name"] for f in fields
                                      if ca.get(f["name"]) != cb.get(f["name"])), "?")
                    diverging = (i, bad_field)
                    break
            if diverging:
                problems.append(
                    f"values differ between {primary} and {name}: "
                    f"{entity} record {diverging[0]} field {diverging[1]}")


def _validate_dataset(out_dir, schema, config):
    """One folder per format under data/; returns (data, findings, files, problems)."""
    entities = {e["name"]: e for e in schema["entities"]}
    problems, files, results = [], [], {}

    data_dir = out_dir / "data"
    if data_dir.is_dir():
        problems.extend(f"unknown format folder: data/{p.name}" for p in sorted(data_dir.iterdir())
                        if p.is_dir() and p.name not in FORMATS)

    for name in FORMATS:
        directory = out_dir / "data" / name
        if not directory.is_dir():
            continue
        data, read = read_format(directory, name, entities)
        files.extend(read)
        problems.extend(f"cannot read data/{name}/{f['file']}: {f['error']}"
                        for f in read if not f["parsed_ok"])
        if data:
            findings = validate_records(schema, data, name in TYPED_FORMATS,
                                        config.get("anomaly_checks", []))
            results[name] = (data, findings)

    if results:
        _compare_formats(entities, results, problems)
        data, findings = next(iter(results.values()))
        problems.extend(f"no data for entity: {name}" for name in entities if name not in data)
        data = {name: data[name] for name in entities if name in data}
    else:
        data, findings = {}, []
        problems.append("no readable data files under data/<format>/")

    return data, findings, files, problems


def _mode(out_dir, config):
    if config.get("mode") in ("api", "pipeline"):
        return config["mode"]
    if (out_dir / "data" / "_checkpoints.jsonl").is_file():
        return "pipeline"
    if (out_dir / "data" / "requests.jsonl").is_file():
        return "api"
    return "dataset"


def _drift_schemas(source, config, drift_schemas):
    """Other schema versions a stream may switch to.

    Without drift_schemas, the file named by a SCHEMA_DRIFT setting is looked up
    next to the base schema file.
    """
    if drift_schemas:
        return [_load(s) for s in drift_schemas]
    if source is None or isinstance(source, dict):
        return []
    paths = [Path(source).parent / Path(d["params"]["to_schema"]).name
             for d in config.get("defects", []) if "to_schema" in d.get("params", {})]
    return [_load(p) for p in paths if p.is_file()]


def _planted_checks(out_dir, config):
    """The config with its statistical checks kept only where the ledger says something was planted for them.

    An outlier or a drift is a flag from statistics: on a skewed field, or in a small batch holding boundary values, it
    also flags ordinary valid data, and nothing in the ledger explains that. Where nothing was planted there is nothing
    to find, so the check is not run there.
    """
    checks = config.get("anomaly_checks") or []
    if not any(c.get("check") in ("outlier", "distribution_drift") for c in checks):
        return config
    try:
        ledger = load_ledger(out_dir / "anomaly_ledger.csv")
    except (ValueError, OSError):
        return config
    outliers = {(r["entity"], r.get("field")) for r in ledger if r.get("expected_check") == "outlier"}
    drifted = any(r.get("expected_check") == "distribution_drift" for r in ledger)
    kept = [c for c in checks
            if not (c.get("check") == "outlier" and (c.get("entity"), c.get("field")) not in outliers)
            and not (c.get("check") == "distribution_drift" and not drifted)]
    return {**config, "anomaly_checks": kept}


def validate(out_dir, schema, config=None, write=True, drift_schemas=()):
    """Re-read the files in out_dir, check them and reconcile with the ledger.

    schema and config are dicts or JSON paths. The mode (dataset, api, pipeline)
    comes from the config, else from the folder layout. drift_schemas lists the
    other schema versions of a pipeline. With write=True this writes
    quality_report.json / .md and fills the manifest's ``results``.
    """
    out_dir = Path(out_dir)
    # Accept either the pack root or the output/ folder inside it: a runner
    # that writes input/, output/ and SYNTHETIC_DATA_NOTICE.md side by side
    # hands us the pack root, not the output/ folder the validator reads.
    if not (out_dir / "data").is_dir() and (out_dir / "output" / "data").is_dir():
        out_dir = out_dir / "output"
    schema_source = schema
    schema, config = _load(schema), _load(config)
    entities = {e["name"]: e for e in schema["entities"]}
    problems = []

    relationships = {r["relationship_id"] for r in schema.get("relationships", [])}
    usable = []
    for rule in schema.get("rules", []):
        reason = rule_functions.definition_problem(rule, relationships)
        if reason:
            problems.append(f"{rule.get('rule_id')} not checked, {reason}")
        else:
            usable.append(rule)
    checked = {**schema, "rules": usable}

    mode = _mode(out_dir, config)
    if mode != "api":
        config = _planted_checks(out_dir, config)
    if mode == "api":
        data, findings, files, found = validate_api(out_dir / "data", checked, config)
    elif mode == "pipeline":
        data, findings, files, found = validate_pipeline(
            out_dir / "data", checked, config,
            _drift_schemas(schema_source, config, drift_schemas))
    else:
        data, findings, files, found = _validate_dataset(out_dir, checked, config)
    problems.extend(found)
    data = {name: data[name] for name in entities if name in data}

    manifest_path = out_dir / "manifest.json"
    manifest = _apply_manifest(manifest_path, out_dir, data, problems)

    try:
        ledger = load_ledger(out_dir / "anomaly_ledger.csv")
    except ValueError as error:
        ledger = []
        problems.append(f"cannot read anomaly_ledger.csv: {error}")
    missed, unexplained = reconcile(findings, ledger)
    if findings and not ledger:
        problems.append(
            "ledger is empty but findings exist: either no defects were planted "
            "or the injector did not record them in anomaly_ledger.csv")
    report = build_report(schema, config, data, findings, ledger, files, problems,
                          expected_rows(ledger), missed, unexplained)

    if write:
        outputs = {"quality_report.json": json.dumps(report, indent=2) + "\n",
                   "quality_report.md": to_markdown(report)}
        if manifest:
            summary = report["summary"]
            manifest["results"] = {"status": summary["status"],
                                   "validity_rate": summary["validity_rate"],
                                   "findings": summary["checks_failed_or_flagged"]}
            outputs["manifest.json"] = json.dumps(manifest, indent=2) + "\n"
        for filename, text in outputs.items():
            (out_dir / filename).write_text(text, encoding="utf-8", newline="\n")
    return report
