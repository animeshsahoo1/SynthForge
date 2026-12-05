"""Pipeline mode: partitioned event files, checkpoints and stream checks.

Record findings: the schema checks plus schema_conformance and late_arrival.
Batch findings (record_position 0, ref = checkpoint id): checkpoint_continuity
fails; volume_profile, distribution_drift and timestamp_continuity are flags.
"""

import re
import statistics
from datetime import timedelta
from decimal import Decimal

from synthforge import rules as rule_functions

from .checks import Finding, validate_records
from .readers import read_jsonl

_CHECKPOINT = re.compile(r"(\D*)(\d+)")
LOG = "_checkpoints.jsonl"


def _stream_entity(schema):
    return next(e for e in schema["entities"] if "stream" in e)


def _read_batches(data_dir, files, problems):
    """[(checkpoint id, [records])] in checkpoint order."""
    try:
        log = read_jsonl(data_dir / LOG)
    except (OSError, ValueError) as error:
        problems.append(f"cannot read data/{LOG}: {type(error).__name__}")
        return []
    batches, listed = [], set()
    for entry in sorted(log, key=lambda e: str(e.get("checkpoint_id"))):
        checkpoint, name = str(entry.get("checkpoint_id")), str(entry.get("file"))
        path = data_dir / name
        listed.add(path.resolve())
        try:
            if not path.resolve().is_relative_to(data_dir.resolve()):
                raise ValueError("file is outside the data folder")
            records = read_jsonl(path)
        except (OSError, ValueError) as error:
            files.append({"file": name, "format": "jsonl", "records": 0,
                          "parsed_ok": False, "error": str(error)})
            problems.append(f"cannot read data/{name}: {type(error).__name__}")
            continue
        files.append({"file": name, "format": "jsonl", "records": len(records),
                      "parsed_ok": True})
        if entry.get("record_count") != len(records):
            problems.append(f"{checkpoint}: log says {entry.get('record_count')} records, "
                            f"file holds {len(records)}")
        batches.append((checkpoint, records))
    problems.extend(f"file not in the checkpoint log: {p.relative_to(data_dir).as_posix()}"
                    for p in sorted(data_dir.rglob("*.jsonl"))
                    if p.name != LOG and p.resolve() not in listed)
    return batches


def _missing_checkpoints(delivered, settings):
    """Checkpoint ids absent from the expected (or observed) sequence."""
    numbers, prefix, width = set(), "CP-", 6
    for checkpoint in delivered:
        match = _CHECKPOINT.fullmatch(checkpoint)
        if match:
            prefix, width = match.group(1), len(match.group(2))
            numbers.add(int(match.group(2)))
    if "checkpoint_start" in settings and "batches" in settings:
        first = settings["checkpoint_start"]
        expected = range(first, first + settings["batches"])
    elif numbers:
        expected = range(min(numbers), max(numbers) + 1)
    else:
        return []
    return [f"{prefix}{n:0{width}d}" for n in expected if n not in numbers]


def validate_pipeline(data_dir, schema, config, drift_schemas=()):
    """Return (data, findings, files, problems) for a pipeline output folder."""
    files, problems = [], []
    entity = _stream_entity(schema)
    name, stream = entity["name"], entity["stream"]
    settings = config.get("pipeline", {})
    batches = _read_batches(data_dir, files, problems)

    records, batch_of = [], []
    for checkpoint, rows in batches:
        for row in rows:
            records.append(row)
            batch_of.append(checkpoint)
        wrong = sum(1 for r in rows if r.get(stream["checkpoint_field"]) != checkpoint)
        if wrong:
            problems.append(f"{checkpoint}: {wrong} records carry another checkpoint id")

    variants = {}
    for other in drift_schemas:
        variants[other["schema_version"]] = _stream_entity(other)["fields"]
    refs = [str(r.get(stream["event_key"], "")) for r in records]
    findings = validate_records(schema, {name: records}, True, refs={name: refs},
                                variants=variants)

    skipped = {f.record_position for f in findings
               if f.check in ("duplicate_record", "primary_key_unique")}
    bad = {(f.record_position, f.field) for f in findings}

    def moment(index, field):
        if (index + 1, field) in bad:
            return None
        return rule_functions.moment(records[index].get(field))

    # Late arrival. A re-delivered copy is only a duplicate.
    allowed = settings.get("allowed_lateness_minutes")
    late = set()
    for index in range(len(records)):
        if allowed is None or index + 1 in skipped:
            continue
        happened = moment(index, stream["event_time_field"])
        arrived = moment(index, stream["ingest_time_field"])
        if happened and arrived and arrived - happened > timedelta(minutes=allowed):
            late.add(index)
            findings.append(Finding(name, refs[index], index + 1, "late_arrival",
                                    stream["ingest_time_field"],
                                    str(records[index][stream["ingest_time_field"]])))

    def batch_finding(checkpoint, check, field=None, value=None, flag=True):
        findings.append(Finding(name, checkpoint, 0, check, field, value, flag))

    missing = _missing_checkpoints([c for c, _ in batches], settings)
    for checkpoint in missing:
        batch_finding(checkpoint, "checkpoint_continuity", flag=False)

    checks = {c.get("check"): c for c in config.get("anomaly_checks", [])}

    # Outliers: valid but unusual values of a field, over the whole stream (a flag, like the other anomaly checks).
    for setting in config.get("anomaly_checks", []):
        field = setting.get("field")
        if setting.get("check") != "outlier" or setting.get("entity") not in (None, name):
            continue
        values = [(index, number) for index, record in enumerate(records)
                  if index + 1 not in skipped and (index + 1, field) not in bad
                  and (number := rule_functions.number(record.get(field))) is not None and number.is_finite()]
        if len(values) < 4:
            continue
        q1, _, q3 = statistics.quantiles([v for _, v in values], n=4, method="inclusive")
        spread = (q3 - q1) * Decimal(str(setting.get("k", 3)))
        for index, number in values:
            if number < q1 - spread or number > q3 + spread:
                findings.append(Finding(name, refs[index], index + 1, "outlier", field, str(number), True))

    if "volume_profile" in checks and batches:
        limit = checks["volume_profile"].get("factor", 3) * statistics.median(
            len(rows) for _, rows in batches)
        for checkpoint, rows in batches:
            if len(rows) > limit:
                batch_finding(checkpoint, "volume_profile", value=str(len(rows)))

    if "distribution_drift" in checks:
        setting = checks["distribution_drift"]
        field, values = setting["field"], {}
        for index, record in enumerate(records):
            value = rule_functions.number(record.get(field))
            if (index + 1 not in skipped and (index + 1, field) not in bad
                    and value is not None and value.is_finite()):
                values.setdefault(batch_of[index], []).append(value)
        means = {c: sum(v) / len(v) for c, v in values.items()
                 if len(v) >= setting.get("min_values", 10)}
        if means:
            middle = statistics.median(means.values())
            factor = Decimal(str(setting.get("factor", 2)))
            for checkpoint, mean in means.items():
                if middle > 0 and (mean > middle * factor or mean < middle / factor):
                    batch_finding(checkpoint, "distribution_drift", field, f"{mean:.2f}")

    if "timestamp_continuity" in checks:
        limit = timedelta(minutes=checks["timestamp_continuity"].get("max_gap_minutes", 30))
        events = sorted(
            (when, batch_of[i]) for i in range(len(records))
            if i + 1 not in skipped and i not in late
            and (when := moment(i, stream["event_time_field"])))
        flagged = set()
        for (before, first), (after, second) in zip(events, events[1:]):
            # A gap across a missing checkpoint is reported as that, not as a gap.
            if after - before > limit and not any(first < m <= second for m in missing):
                if second not in flagged:
                    flagged.add(second)
                    batch_finding(second, "timestamp_continuity",
                                  stream["event_time_field"], str(after - before))

    return {name: records}, findings, files, problems
