"""Pipeline mode end to end on a stream the engine has never seen: a made-up bike share.

The checker below reads only the written pack (partitions, checkpoint log, ledger) and knows the schema by heart.
It uses no engine or validator code, so it is a second opinion on both.
"""
import copy
import csv
import json
import re
import statistics
from collections import Counter
from datetime import datetime, timedelta

import pytest

from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.validate import validate

STREAM, ENTITY = "ride_events", "ride_events"


def field(name, kind, required=True, **more):
    return {"name": name, "type": kind, "required": required, **more}


def stamp(name):
    return field(name, "timestamp", min="2026-01-01T00:00:00Z", max="2026-12-31T23:59:59Z")


FIELDS = [
    field("ride_event_id", "uuid"),
    field("bike_id", "string", pattern="^BK-[0-9]{5}$"),
    field("event_type", "category", enum=["UNLOCK", "LOCK", "FAULT"]),
    stamp("occurred_at"),
    stamp("received_at"),
    field("distance_km", "decimal", min=0.1, max=30.0, scale=2),
    field("battery_pct", "integer", min=0, max=100),
    field("station", "object", fields=[field("code", "string", pattern="^ST-[0-9]{3}$"),
                                       field("dock", "integer", min=1, max=40)]),
    field("fault_code", "category", required=False, enum=["CHAIN", "BRAKE", "LOCK_JAM"]),
    field("checkpoint_id", "string", pattern="^CP-[0-9]{6}$"),
    field("schema_version", "category", enum=["1.0.0"]),
]


def schema(version="1.0.0", fields=FIELDS):
    return {
        "canonical_version": "1.0", "schema_id": "ride_events", "schema_version": version,
        "title": "Made-up bike share events",
        "entities": [{"name": ENTITY, "primary_key": ["ride_event_id"], "fields": copy.deepcopy(fields),
                      "stream": {"event_key": "ride_event_id", "event_time_field": "occurred_at",
                                 "ingest_time_field": "received_at", "checkpoint_field": "checkpoint_id",
                                 "schema_version_field": "schema_version",
                                 "delivery_fields": ["received_at", "checkpoint_id"]}}],
        "relationships": [],
        "rules": [{"rule_id": "R01", "entity": ENTITY, "type": "compare", "left": "received_at", "operator": ">=",
                   "right": "occurred_at"},
                  {"rule_id": "R02", "entity": ENTITY, "type": "status_dependent", "field": "event_type",
                   "cases": [{"in": ["UNLOCK"], "empty": ["fault_code"]}]}],
    }


def next_schema():
    fields = copy.deepcopy(FIELDS)
    at = next(i for i, f in enumerate(fields) if f["name"] == "distance_km")
    fields[at] = field("distance_metres", "integer", min=100, max=30000)
    fields[-1]["enum"] = ["2.0.0"]
    return schema("2.0.0", fields)


SOME = [0, 1, 2, 4, 6, 9]
RULES = [
    ("S01", "MISSING_BATCH", {"batch": 5}, None, {}),
    ("S02", "SCHEMA_DRIFT", {"from_batch": 10}, None, {}),
    ("S03", "VOLUME_SPIKE", {"batch": 7}, None, {"multiplier": 4}),
    ("S04", "TIMESTAMP_GAP", {"batch": 8}, None, {"gap_minutes": 40}),
    ("S05", "DISTRIBUTION_SHIFT", {"batch": 3, "field": "battery_pct"}, None, {}),
    ("S06", "DUPLICATE_RECORD", {"from_batches": [0, 1, 2], "to_batch": 4}, 4, {}),
    ("S07", "LATE_OR_OUT_OF_ORDER_EVENT", {"from_batches": [1, 2], "to_batch": 6}, 5, {}),
    ("S08", "INVALID_ENUM", {"field": "event_type", "batches": SOME}, 3, {"value": "TELEPORT"}),
    ("S09", "OUT_OF_RANGE", {"field": "distance_km", "batches": SOME}, 2, {"mode": "far"}),
    ("S10", "MALFORMED_DATE", {"field": "occurred_at", "batches": SOME}, 2, {}),
    ("S11", "MISSING_FIELD", {"field": "bike_id", "batches": SOME}, 2, {}),
    ("S12", "INCONSISTENT_FIELD_COMBINATION", {"rule": "R01", "batches": SOME}, 2, {}),
    ("S13", "INCONSISTENT_FIELD_COMBINATION", {"rule": "R02", "batches": SOME}, 2, {}),
]
CHECKS = [{"check": "volume_profile", "factor": 3},
          {"check": "distribution_drift", "field": "battery_pct", "factor": 1.4, "min_values": 10},
          {"check": "timestamp_continuity", "max_gap_minutes": 30}]


def config(seed=7, rules=True, **changes):
    made = {
        "config_id": "PIPE-ride-share", "mode": "pipeline", "seed": seed, "profile": "valid",
        "schema": {"path": "ride_events"},
        "pipeline": {"stream": STREAM, "start": "2026-05-04T00:00:00Z", "batches": 12, "batch_minutes": 60,
                     "events_per_batch": 40, "events_minute_window": [0, 50], "allowed_lateness_minutes": 60,
                     "checkpoint_start": 501},
        "distributions": {"battery_pct": {"type": "normal", "mean": 55, "stddev": 7, "min": 25, "max": 85},
                          "distance_km": {"type": "normal", "mean": 4, "stddev": 1, "min": 1, "max": 9}},
        "quality_mix": {}, "anomaly_checks": copy.deepcopy(CHECKS), "outputs": {"formats": ["jsonl"]},
        "defects": [],
    }
    if rules:
        for rule_id, defect, target, count, params in RULES:
            rule = {"id": rule_id, "defect_id": defect, "target": copy.deepcopy(target), "params": dict(params)}
            if count:
                rule["count"] = count
            made["defects"].append(rule)
    made.update(changes)
    return made


# ------------------------------------------------------------------ the independent checker

def when(value):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return None


def problems(row):
    """(field, what is wrong) for one event, version 1 or 2, written out by hand."""
    out = []
    old = row.get("schema_version") == "1.0.0"
    for name in ("ride_event_id", "bike_id", "event_type", "occurred_at", "received_at", "battery_pct", "station",
                 "checkpoint_id", "schema_version", "distance_km" if old else "distance_metres"):
        if row.get(name) in (None, ""):
            out.append((name, "required"))
    if row.get("bike_id") and not re.fullmatch(r"BK-[0-9]{5}", row["bike_id"]):
        out.append(("bike_id", "pattern"))
    if row.get("event_type") not in (None, "UNLOCK", "LOCK", "FAULT"):
        out.append(("event_type", "enum"))
    name, low, high = ("distance_km", 0.1, 30) if old else ("distance_metres", 100, 30000)
    for name, low, high in ((name, low, high), ("battery_pct", 0, 100)):
        if row.get(name) in (None, ""):
            continue
        try:
            if not low <= float(row[name]) <= high:
                out.append((name, "range"))
        except (TypeError, ValueError):
            out.append((name, "type"))
    for name in ("occurred_at", "received_at"):
        if row.get(name) and when(row[name]) is None:
            out.append((name, "format"))
    happened, arrived = when(row.get("occurred_at")), when(row.get("received_at"))
    if happened and arrived and arrived < happened:
        out.append(("R01", "rule"))
    if row.get("event_type") == "UNLOCK" and row.get("fault_code"):
        out.append(("R02", "rule"))
    return out


def read_pack(root):
    data = root / "output" / "data"
    log = [json.loads(line) for line in (data / "_checkpoints.jsonl").read_text(encoding="utf-8").splitlines()]
    files = {entry["file"]: [json.loads(line) for line in (data / entry["file"]).read_text(encoding="utf-8").splitlines()]
             for entry in log}
    [path] = root.rglob("anomaly_ledger.csv")
    with open(path, encoding="utf-8", newline="") as handle:
        ledger = list(csv.DictReader(handle))
    return log, files, ledger


def look(log, files, last=512):
    """Everything wrong with the delivered stream: per event line, and per checkpoint."""
    events, batches = Counter(), Counter()
    seen, counts, battery, times = set(), {}, {}, []
    for entry in log:
        checkpoint, rows = entry["checkpoint_id"], files[entry["file"]]
        assert entry["record_count"] == len(rows)
        counts[checkpoint] = len(rows)
        values = []
        for line, row in enumerate(rows, 1):
            where = f"{entry['file']}:{line}"
            message = json.dumps({k: v for k, v in row.items() if k not in ("received_at", "checkpoint_id")},
                                 sort_keys=True)
            if message in seen:
                events[where, "duplicate"] += 1
                continue
            seen.add(message)
            assert row["checkpoint_id"] == checkpoint
            if row["schema_version"] != "1.0.0":
                events[where, "new_version"] += 1
            wrong = problems(row)
            for _, what in wrong:
                events[where, what] += 1
            happened, arrived = when(row.get("occurred_at")), when(row.get("received_at"))
            if happened and arrived and arrived - happened > timedelta(minutes=60):
                events[where, "late"] += 1
            elif happened:
                times.append((happened, int(checkpoint[3:])))
            if not wrong:
                values.append(float(row["battery_pct"]))
        if len(values) >= 10:
            battery[checkpoint] = statistics.mean(values)
    numbers = sorted(int(c[3:]) for c in counts)
    absent = set(range(501, last + 1)) - set(numbers)
    for n in absent:
        batches[f"CP-{n:06d}", "missing"] += 1
    usual = statistics.median(counts.values())
    for checkpoint, count in counts.items():
        if count > 3 * usual:
            batches[checkpoint, "spike"] += 1
    middle = statistics.median(battery.values())
    for checkpoint, mean in battery.items():
        if mean > 1.4 * middle or mean < middle / 1.4:
            batches[checkpoint, "shift"] += 1
    times.sort()
    for (before, a), (after, b) in zip(times, times[1:]):
        if after - before > timedelta(minutes=30) and not any(a < n < b for n in absent):
            batches[f"CP-{b:06d}", "gap"] += 1
    return events, batches


EVENT_DEFECTS = {"DUPLICATE_RECORD": "duplicate", "LATE_OR_OUT_OF_ORDER_EVENT": "late", "INVALID_ENUM": "enum",
                 "OUT_OF_RANGE": "range", "MALFORMED_DATE": "format", "MISSING_FIELD": "required",
                 "INCONSISTENT_FIELD_COMBINATION": "rule", "SCHEMA_DRIFT": "new_version"}
BATCH_DEFECTS = {"MISSING_BATCH": "missing", "VOLUME_SPIKE": "spike", "DISTRIBUTION_SHIFT": "shift",
                 "TIMESTAMP_GAP": "gap"}


def claimed(ledger, log):
    """The same two tallies, taken from the ledger."""
    events, batches = Counter(), Counter()
    for row in ledger:
        defect = row["defect_id"]
        if defect in BATCH_DEFECTS:
            found = re.findall(r"CP-[0-9]{6}", " ".join(str(v) for v in row.values()))
            checkpoint = found[0] if found else next(
                entry["checkpoint_id"] for entry in log if any(entry["file"] in str(v) for v in row.values()))
            batches[checkpoint, BATCH_DEFECTS[defect]] += 1
        elif defect in EVENT_DEFECTS:
            [where] = {m for v in row.values() for m in re.findall(r"\S+\.jsonl:[0-9]+", str(v))}
            events[where, EVENT_DEFECTS[defect]] += 1
    return events, batches


def build(tmp_path, made, newer=None):
    base = schema()
    result = run(base, made, tmp_path / "pack", default_stages(validate=lambda root: validate(root, base, made)),
                 make_zip=False, drift_schema=newer)
    return tmp_path / "pack", result.manifest["results"]["summary"]


def clean_of(summary):
    return summary["status"], summary["missed_defects"], summary["unexplained_findings"]


# ------------------------------------------------------------------ tests

def test_the_clean_stream_has_nothing_to_find(tmp_path):
    root, summary = build(tmp_path, config(rules=False))
    log, files, ledger = read_pack(root)
    assert len(log) == 12 and ledger == [] and look(log, files) == (Counter(), Counter())
    assert clean_of(summary) == ("PASS", 0, 0)


@pytest.mark.parametrize("seed", [7])
def test_every_kind_of_defect_is_where_the_ledger_says_and_nowhere_else(tmp_path, seed):
    root, summary = build(tmp_path, config(seed), next_schema())
    log, files, ledger = read_pack(root)
    assert {row["defect_id"] for row in ledger} == set(EVENT_DEFECTS) | set(BATCH_DEFECTS)
    assert look(log, files) == claimed(ledger, log)
    assert clean_of(summary) == ("PASS", 0, 0)


@pytest.mark.parametrize("profile,batches", [("anomaly_rich", 5), ("schema_drift", 12), ("negative", 12),
                                             ("mixed_quality", 12), ("high_volume", 12)])
def test_a_profile_alone_agrees_with_the_independent_checker(tmp_path, profile, batches):
    made = config(rules=False, profile=profile)
    made["pipeline"]["batches"] = batches
    root, summary = build(tmp_path, made)
    assert clean_of(summary) == ("PASS", 0, 0)
    if profile == "schema_drift":  # the engine derives its own next version, which this checker does not know
        return
    log, files, ledger = read_pack(root)
    if any(row["defect_id"] == "SCHEMA_DRIFT" for row in ledger):
        return
    events, stream_wide = look(log, files, last=500 + batches)
    expected_events, expected_batches = claimed(ledger, log)
    assert stream_wide == expected_batches
    for delivery in ("duplicate", "late"):
        assert {k for k in events if k[1] == delivery} == {k for k in expected_events if k[1] == delivery}
    listed = {m for row in ledger for v in row.values() for m in re.findall(r"\S+\.jsonl:[0-9]+", str(v))}
    assert {where for where, _ in events} <= listed  # no event is broken without the ledger saying so


def test_batches_left_to_the_engine_are_still_found(tmp_path):
    made = config(rules=False)
    made["defects"] = [{"id": f"U{n}", "defect_id": name, "target": {"entity": ENTITY}}
                       for n, name in enumerate(BATCH_DEFECTS, 1)]
    root, summary = build(tmp_path, made)
    log, files, ledger = read_pack(root)
    assert sorted(row["defect_id"] for row in ledger) == sorted(BATCH_DEFECTS)
    assert look(log, files) == claimed(ledger, log)
    assert clean_of(summary) == ("PASS", 0, 0)


def test_boundary_events_look_clean_to_the_checker(tmp_path):
    made = config()
    made["boundary_cases"] = [
        {"id": "B1", "target": {"entity": ENTITY, "field": "distance_km"}, "params": {"side": "max"}},
        {"id": "B2", "target": {"entity": ENTITY, "field": "battery_pct"}, "params": {"side": "min"}},
        {"id": "B3", "target": {"entity": ENTITY, "rule": "R01"}, "params": {"side": "rule_edge"}}]
    root, summary = build(tmp_path, made, next_schema())
    log, files, ledger = read_pack(root)
    assert sorted(r["config_rule_id"] for r in ledger if r["case_class"] == "boundary_valid") == ["B1", "B2", "B3"]
    assert look(log, files) == claimed([r for r in ledger if r["case_class"] != "boundary_valid"], log)
    assert clean_of(summary) == ("PASS", 0, 0)


def test_the_same_seed_writes_the_same_bytes(tmp_path):
    first, _ = build(tmp_path / "a", config(), next_schema())
    second, _ = build(tmp_path / "b", config(), next_schema())
    data = sorted(p.relative_to(first) for p in (first / "output" / "data").rglob("*.jsonl"))
    assert data and all((first / p).read_bytes() == (second / p).read_bytes() for p in data)
