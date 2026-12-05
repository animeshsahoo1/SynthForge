"""Match findings against the anomaly ledger, both ways."""

import csv
from collections import Counter


def load_ledger(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        needed = {"entity", "record_ref", "expected_check", "defect_id"}
        missing = needed - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
        rows = list(reader)
        if any(None in row or None in row.values() for row in rows):
            raise ValueError("a row's column count differs from the header")
        return rows


def expected_rows(ledger):
    return [r for r in ledger if r["expected_check"] not in ("", "none")]


def _explains(row, finding):
    """Same record and check; the field too, except for rules (several fields)."""
    if (row["entity"], row["record_ref"], row["expected_check"]) != (
            finding.entity, finding.record_ref, finding.check):
        return False
    field = row.get("field")
    return not field or finding.field is None or finding.check.startswith("rule:") \
        or finding.field == field


def reconcile(findings, ledger):
    """(missed ledger rows, unexplained findings), matched one to one."""
    unmatched = {}
    for finding in findings:
        key = (finding.entity, finding.record_ref, finding.check)
        unmatched.setdefault(key, []).append(finding)
    missed = []
    for row in expected_rows(ledger):
        candidates = unmatched.get(
            (row["entity"], row["record_ref"], row["expected_check"]), [])
        match = next((f for f in candidates if _explains(row, f)), None)
        if match is None:
            missed.append(row)
        else:
            candidates.remove(match)
    unexplained = [f.to_dict() for group in unmatched.values() for f in group]
    return missed, unexplained
