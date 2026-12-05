"""Test-only stream checker, standing in for person 4's validator.

findings(...) -> Counter of (location, check); location is "path:line" for events, a checkpoint id for batches.
"""
import json
import statistics
from collections import Counter
from datetime import datetime

from oracle import as_text, findings as table_findings

FMT = "%Y-%m-%dT%H:%M:%SZ"


def _time(text):
    try:
        return datetime.strptime(as_text(text), FMT)
    except (TypeError, ValueError):
        return None


def _row_checks(schema, entity, row):
    import copy
    one = copy.copy(schema)
    one.entities = [entity]
    return [check for _, _, check in table_findings(one, {entity.name: [row]})]


def findings(schema, result, field="weight_kg"):
    entity = schema.entities[0]
    found, seen, counts, means, times = Counter(), set(), {}, {}, []
    for log in result.checkpoints:
        cp, rows = log["checkpoint_id"], result.partitions[log["file"]]
        assert log["record_count"] == len(rows)
        counts[cp] = len(rows)
        values = []
        for line, row in enumerate(rows, 1):
            where = f"{log['file']}:{line}"
            key = json.dumps({k: v for k, v in row.items() if k not in entity.stream["delivery_fields"] and not k.startswith("_")},
                             sort_keys=True, default=str)
            if key in seen:
                found[where, "duplicate_record"] += 1
                continue
            seen.add(key)
            current = entity
            if row.get("schema_version") != schema.schema_version:
                found[where, "schema_conformance"] += 1
                current = result.next_entity
            checks = _row_checks(schema, current, row)
            for check in checks:
                found[where, check] += 1
            happened, arrived = _time(row.get("event_time")), _time(row.get("ingest_time"))
            late = happened and arrived and (arrived - happened).total_seconds() > 3600
            if late:
                found[where, "late_arrival"] += 1
            elif happened:
                times.append((happened, cp))
            if field in row and not checks and not isinstance(row[field], str):
                values.append(float(row[field]))
        if len(values) >= 10:
            # median, because heavy outlier injection moves the mean of every batch
            means[cp] = statistics.median(values)
    numbers = [int(c[3:]) for c in counts]
    for n in range(min(numbers), max(numbers) + 1):
        if f"CP-{n:06d}" not in counts:
            found[f"CP-{n:06d}", "checkpoint_continuity"] += 1
    median = statistics.median(counts.values())
    for cp, count in counts.items():
        if count > 3 * median:
            found[cp, "volume_profile"] += 1
    if means:
        middle = statistics.median(means.values())
        for cp, mean in means.items():
            if mean > 2 * middle or mean < middle / 2:
                found[cp, "distribution_drift"] += 1
    times.sort()
    for (before, a), (after, b) in zip(times, times[1:]):
        explained = int(b[3:]) - int(a[3:]) > 1 and any(f"CP-{n:06d}" not in counts
                                                         for n in range(int(a[3:]) + 1, int(b[3:])))
        if (after - before).total_seconds() > 1800 and not explained:
            found[b, "timestamp_continuity"] += 1
    return found


def expected(ledger):
    return Counter((e.record_position or e.record_ref, e.expected_check) for e in ledger if e.expected_check != "none")
