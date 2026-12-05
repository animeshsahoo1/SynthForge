"""Validate a written output folder: validate(out_dir, schema, config)."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from synthforge import rules as rule_functions
from synthforge.report import build_report, to_markdown

from .checks import Finding, canonical_record, validate_records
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
            problems.append(f"findings differ between {primary} and {name}")
        for entity, records in data.items():
            if entity not in entities:
                continue
            fields = entities[entity]["fields"]
            position = next(
                (i for i, (a, b) in enumerate(zip(records, other[entity]), 1)
                 if canonical_record(fields, a) != canonical_record(fields, b)), None)
            if position:
                problems.append(
                    f"values differ between {primary} and {name}: {entity} record {position}")


def validate(out_dir, schema, config=None, write=True):
    """Re-read the files in out_dir, check them and reconcile with the ledger.

    schema and config are dicts or JSON paths. With write=True this writes
    quality_report.json / .md and fills the manifest's ``results``.
    Dataset mode only: pipeline and API layouts are not handled yet.
    """
    out_dir = Path(out_dir)
    schema, config = _load(schema), _load(config)
    entities = {e["name"]: e for e in schema["entities"]}
    problems, files, results = [], [], {}

    relationships = {r["relationship_id"] for r in schema.get("relationships", [])}
    usable = []
    for rule in schema.get("rules", []):
        reason = rule_functions.definition_problem(rule, relationships)
        if reason:
            problems.append(f"{rule.get('rule_id')} not checked, {reason}")
        else:
            usable.append(rule)
    checked = {**schema, "rules": usable}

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
            findings = validate_records(checked, data, name in TYPED_FORMATS,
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

    manifest_path = out_dir / "manifest.json"
    manifest = _apply_manifest(manifest_path, out_dir, data, problems)

    try:
        ledger = load_ledger(out_dir / "anomaly_ledger.csv")
    except ValueError as error:
        ledger = []
        problems.append(f"cannot read anomaly_ledger.csv: {error}")
    missed, unexplained = reconcile(findings, ledger)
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
