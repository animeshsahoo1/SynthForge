"""Quality report as a dict and as Markdown."""

from collections import Counter


def build_report(schema, config, data, findings, ledger, files, problems,
                 rows, missed, unexplained):
    """rows are the ledger rows that expect a finding."""
    failures = [f for f in findings if not f.flag]
    # API mode: a body that does not parse leaves no row, so later requests shift down and share a position with it;
    # the request id (API-007, BATCH-01#3, ...) is what tells the rows apart there.
    by_ref = config.get("mode") == "api"
    bad_rows = {(f.entity, (f.record_ref if by_ref and f.record_ref else f.record_position)) for f in failures if f.record_position}
    bad_per_entity = Counter(entity for entity, _ in bad_rows)
    total = sum(map(len, data.values()))
    expected = Counter((r["entity"], r["expected_check"]) for r in rows)
    actual = Counter((f.entity, f.check) for f in findings)

    return {
        "report_version": "1.0",
        "config_id": config.get("config_id"),
        "schema_id": schema.get("schema_id"),
        "schema_version": schema.get("schema_version"),
        "seed": config.get("seed"),
        "summary": {
            "status": "PASS" if not (missed or unexplained or problems) else "FAIL",
            "total_records": total,
            "valid_records": total - len(bad_rows),
            "validity_rate": round((total - len(bad_rows)) / total, 4) if total else 0.0,
            "ledger_entries": len(ledger),
            "deliberate_failures_expected": len(rows),
            "checks_failed_or_flagged": len(findings),
            "missed_defects": len(missed),
            "unexplained_findings": len(unexplained),
        },
        "volume": [{"entity": e, "generated": len(r)} for e, r in data.items()],
        "quality_mix": [
            {"entity": e, "records": len(r),
             "detected_bad_rows": bad_per_entity[e],
             "flagged_anomaly_rows": len({f.record_position for f in findings
                                          if f.flag and f.record_position and f.entity == e}),
             "validity_rate": round(1 - bad_per_entity[e] / len(r), 4) if r else 1.0}
            for e, r in data.items()
        ],
        "defects_by_type": [
            {"defect_id": d, "injected_rows": n,
             "detected_rows": n - sum(1 for m in missed if m["defect_id"] == d)}
            for d, n in sorted(Counter(r["defect_id"] for r in rows).items())
        ],
        "checks": [
            {"entity": e, "check": c, "expected": expected[(e, c)], "actual": actual[(e, c)],
             "match": expected[(e, c)] == actual[(e, c)]}
            for e, c in sorted(set(expected) | set(actual))
        ],
        "referential_integrity": [
            {"relationship_id": r["relationship_id"], "parent": r["parent"], "child": r["child"],
             "violations_found": sum(
                 1 for f in failures
                 if f.entity == r["child"] and f.field == "|".join(r["child_key"])
                 and f.check in ("referential_integrity", "cardinality"))}
            for r in schema.get("relationships", [])
        ],
        "rule_conformance": [
            {"rule_id": r["rule_id"], "entity": r["entity"], "description": r.get("description"),
             "violations_found": actual[(r["entity"], f"rule:{r['rule_id']}")]}
            for r in schema.get("rules", [])
        ],
        "outputs": files,
        "problems": problems,
        "findings": [f.to_dict() for f in findings],
        "missed_defects": missed,
        "unexplained_findings": unexplained,
    }


def _table(title, rows, columns):
    if not rows:
        return []
    lines = ["", f"## {title}", "", "| " + " | ".join(columns) + " |",
             "|" + "---|" * len(columns)]
    for row in rows:
        cells = (str(row.get(c, "")).replace("|", "\\|") for c in columns)
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def to_markdown(report):
    summary = report["summary"]
    lines = [f"# Quality report: {report['config_id'] or report['schema_id']}", "",
             f"**Status: {summary['status']}**"]
    lines += _table("Summary", [{"measure": k, "value": v} for k, v in summary.items()],
                    ["measure", "value"])
    lines += _table("Quality mix", report["quality_mix"],
                    ["entity", "records", "detected_bad_rows", "flagged_anomaly_rows",
                     "validity_rate"])
    lines += _table("Defects by type", report["defects_by_type"],
                    ["defect_id", "injected_rows", "detected_rows"])
    lines += _table("Checks", report["checks"], ["entity", "check", "expected", "actual", "match"])
    lines += _table("Referential integrity", report["referential_integrity"],
                    ["relationship_id", "parent", "child", "violations_found"])
    lines += _table("Rule conformance", report["rule_conformance"],
                    ["rule_id", "entity", "violations_found"])
    lines += _table("Files read", report["outputs"], ["file", "format", "records", "parsed_ok"])
    if report["problems"]:
        lines += ["", "## Problems", ""] + [f"- {p}" for p in report["problems"]]
    return "\n".join(lines) + "\n"
