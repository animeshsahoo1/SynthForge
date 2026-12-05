"""The stream model and the batch defects: spike, gap, shift, re-delivery, late events, missing batch.

Batch n covers [start + n*batch_minutes, start + (n+1)*batch_minutes). Checkpoint ids are consecutive.
"""
import copy
import statistics
from datetime import timedelta

from ...fields import format_temporal, native_like, parse_timestamp, quantize, value_at
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_value
from ...planner.allocate import Shortfall


class Stream:
    def __init__(self, entity, settings: dict, events: list):
        meta = entity.stream
        if not meta:
            raise ValueError(f"{entity.name} has no stream metadata")
        self.entity, self.settings = entity, settings
        self.event_time = meta["event_time_field"]
        self.ingest_time = meta["ingest_time_field"]
        self.checkpoint = meta["checkpoint_field"]
        self.version = meta["schema_version_field"]
        self.name = settings.get("stream", entity.name)
        self.start = parse_timestamp(settings["start"])
        self.length = timedelta(minutes=settings["batch_minutes"])
        self.window = settings.get("events_minute_window", [0, settings["batch_minutes"]])
        self.lateness = timedelta(minutes=settings.get("allowed_lateness_minutes", 60))
        self.batches = [[] for _ in range(settings["batches"])]
        self.missing: set = set()
        self.reserved: set = set()  # ids of rows that already carry a delivery defect or served as a source
        self.copies: set = set()  # ids of re-delivered copies
        self.drift_from = None  # first batch of the newer schema, when the stream drifts
        self.renamed: set = set()  # fields the newer schema renames or drops
        self.checks: dict = {}  # the config's anomaly checks by name
        self.shifted: set = set()  # batches whose distribution was moved
        for event in events:
            at = parse_timestamp(value_at(event, self.event_time))
            n = None if at is None else (at - self.start) // self.length
            if n is None or not 0 <= n < len(self.batches):
                raise ValueError(f"clean event outside the stream window: {value_at(event, self.event_time)!r}")
            self.batches[n].append(event)

    def window_start(self, n: int):
        return self.start + n * self.length

    def checkpoint_id(self, n: int) -> str:
        return f"CP-{self.settings.get('checkpoint_start', 1) + n:06d}"

    def partition(self, n: int) -> str:
        at = self.window_start(n)
        return f"{self.name}/ingest_date={at:%Y-%m-%d}/hour={at:%H}/part-00000.jsonl"

    @staticmethod
    def put_time(row: dict, field: str, at) -> None:
        """Write a time into a row in the type the cell already has (a real datetime stays one)."""
        row[field] = native_like(row.get(field), format_temporal(at, "timestamp"), "timestamp")

    def deliver(self, row: dict, n: int, at) -> None:
        self.put_time(row, self.ingest_time, at)
        row[self.checkpoint] = self.checkpoint_id(n)

    def arrival_in(self, n: int, rng):
        low = int(self.window[0] * 60)
        high = int(self.length.total_seconds()) - 1
        return self.window_start(n) + timedelta(seconds=rng.randint(low, high))

    def batch_entry(self, rule, case_class, check, n, field="", notes="") -> LedgerEntry:
        return LedgerEntry(rule.id, case_class, rule.defect_id, self.entity.name, check,
                           record_ref=self.checkpoint_id(n), field=field, notes=notes)

    def check_batch(self, n) -> int:
        if not isinstance(n, int) or not 0 <= n < len(self.batches):
            raise ValueError(f"batch {n!r} is outside 0..{len(self.batches) - 1}")
        return n


def volume_spike(stream, rule, rng, new_event):
    n = stream.check_batch(rule.target["batch"])
    multiplier = rule.params.get("multiplier", 4)
    if new_event is None:
        return [], Shortfall(rule.id, rule.defect_id, 1, 0, "no event factory to create the extra volume")
    # Batches differ in size, and the volume check compares with the median batch: size the spike from that median.
    typical = statistics.median(len(rows) for rows in stream.batches)
    extra = max(int(len(stream.batches[n]) * (multiplier - 1)), int(typical * multiplier) + 1 - len(stream.batches[n]))
    stream.batches[n] += [new_event(n, i) for i in range(extra)]
    notes = f"x{multiplier:g} normal volume; {len(stream.batches[n])} events in batch"
    return [stream.batch_entry(rule, "anomaly", "volume_profile", n, notes=notes)], None


def timestamp_gap(stream, rule, rng, new_event):
    n = stream.check_batch(rule.target["batch"])
    gap = rule.params.get("gap_minutes", 40) * 60
    low, high = (m * 60 for m in stream.window)
    if gap >= high:
        return [], Shortfall(rule.id, rule.defect_id, 1, 0, "gap is as long as the event window")
    for row in stream.batches[n]:
        at = parse_timestamp(row[stream.event_time])
        delay = parse_timestamp(row[stream.ingest_time]) - at
        offset = (at - stream.window_start(n)).total_seconds()
        moved = gap + (offset - low) * (high - gap) / max(high - low, 1)
        at = stream.window_start(n) + timedelta(seconds=int(moved))
        stream.put_time(row, stream.event_time, at)
        stream.put_time(row, stream.ingest_time, at + delay)
    notes = f"no events in the first {gap // 60} minutes of the batch; {len(stream.batches[n])} events in batch"
    return [stream.batch_entry(rule, "anomaly", "timestamp_continuity", n, notes=notes)], None


def _batch_mean(rows, name):
    values = [float(r[name]) for r in rows if r.get(name) is not None]
    return (sum(values) / len(values), len(values)) if values else (None, 0)


def _stands_out(stream, name: str, n: int) -> bool:
    """Would the drift check report batch n? (Batches after a drift that renames the field have no values.)"""
    setting = stream.checks.get("distribution_drift", {})
    factor, fewest = setting.get("factor", 2), setting.get("min_values", 10)
    end = stream.drift_from if stream.drift_from is not None and name in stream.renamed else len(stream.batches)
    means = {i: mean for i, rows in enumerate(stream.batches[:end]) if i not in stream.missing
             for mean, values in [_batch_mean(rows, name)] if values >= fewest}
    if n not in means:
        return False
    middle = statistics.median(means.values())
    return middle > 0 and (means[n] > middle * factor or means[n] < middle / factor)


def distribution_shift(stream, rule, rng, new_event):
    n = stream.check_batch(rule.target["batch"])
    name = rule.target["field"]
    f = stream.entity.field(name)
    if f.type not in ("integer", "decimal"):
        return [], Shortfall(rule.id, rule.defect_id, 1, 0, "only numeric fields have a drift check")
    values = [float(r[name]) for batch in stream.batches for r in batch if r.get(name) is not None]
    usual = sum(values) / max(len(values), 1)
    factor = stream.checks.get("distribution_drift", {}).get("factor", 2)
    # the mean the rule asks for; otherwise well above what the check tolerates, and well below if the field cannot rise
    tries = [rule.params["mean"]] if "mean" in rule.params else [usual * factor * 1.5, usual / (factor * 1.5)]
    before = [row.get(name) for row in stream.batches[n]]
    for mean in tries:
        stddev = rule.params.get("stddev", abs(mean) / 12)
        for row, old in zip(stream.batches[n], before):
            if old is None:
                continue
            value = rng.gauss(mean, stddev)
            value = max(value, f.min) if f.min is not None else value
            value = min(value, f.max) if f.max is not None else value
            row[name] = quantize(round(value) if f.type == "integer" else value, f)
        if _stands_out(stream, name, n):
            stream.shifted.add(n)
            notes = f"{name} drawn from normal(mean {mean:g}, sd {stddev:g}); {len(stream.batches[n])} events in batch"
            return [stream.batch_entry(rule, "anomaly", "distribution_drift", n, field=name, notes=notes)], None
    for row, old in zip(stream.batches[n], before):
        if old is not None:
            row[name] = old
    return [], Shortfall(rule.id, rule.defect_id, 1, 0,
                         f"{name} cannot move far enough within its limits (or the batch has too few values) "
                         f"for the drift check, factor {factor:g}, to report it")


def _sources(stream, rule, rng, target: int, earliest_gap: int):
    wanted = rule.target.get("from_batches") or list(range(max(target - earliest_gap, 0)))
    if rule.defect_id == "DUPLICATE_RECORD" and stream.drift_from is not None:
        wanted = [b for b in wanted if b < stream.drift_from]  # the copy must still match its original after drift
    pool = [(b, row) for b in wanted if b < target and b not in stream.missing
            for row in stream.batches[stream.check_batch(b)] if id(row) not in stream.reserved]
    rng.shuffle(pool)
    count = rule.count if rule.count is not None else 1
    return pool[:count], count


def redelivery(stream, rule, rng, new_event):
    """DUPLICATE_RECORD in a stream: the same event arrives again in a later batch."""
    target = stream.check_batch(rule.target["to_batch"])
    picked, count = _sources(stream, rule, rng, target, 0)
    entries = []
    for source, row in picked:
        duplicate = copy.deepcopy(row)
        stream.deliver(duplicate, target, stream.arrival_in(target, rng))
        stream.batches[target].append(duplicate)
        stream.reserved.update((id(row), id(duplicate)))
        stream.copies.add(id(duplicate))
        notes = (f"first delivered in {stream.checkpoint_id(source)}, re-delivered in "
                 f"{stream.checkpoint_id(target)} with new {stream.ingest_time}")
        entries.append(LedgerEntry(rule.id, "bad", rule.defect_id, stream.entity.name, "duplicate_record",
                                   record_ref=record_ref(duplicate, stream.entity), notes=notes, row=duplicate))
    short = Shortfall(rule.id, rule.defect_id, count, len(picked), "not enough earlier events")
    return entries, short if len(picked) < count else None


def late_event(stream, rule, rng, new_event):
    target = stream.check_batch(rule.target.get("to_batch", rule.params.get("to_batch")))
    # An event from at least this many batches back is certainly beyond the allowed lateness.
    gap = int(stream.lateness / stream.length) + 1
    picked, count = _sources(stream, rule, rng, target, gap)
    entries = []
    for source, row in picked:
        at = stream.arrival_in(target, rng)
        if at - parse_timestamp(row[stream.event_time]) <= stream.lateness:
            continue
        original, happened = row[stream.ingest_time], row[stream.event_time]
        stream.batches[source] = [r for r in stream.batches[source] if r is not row]
        stream.deliver(row, target, at)
        stream.batches[target].append(row)
        stream.reserved.add(id(row))
        notes = (f"{stream.event_time} {happened} belongs to {stream.checkpoint_id(source)} but delivered in "
                 f"{stream.checkpoint_id(target)}")
        entries.append(LedgerEntry(rule.id, "bad", rule.defect_id, stream.entity.name, "late_arrival",
                                   record_ref=record_ref(row, stream.entity), field=stream.ingest_time,
                                   original_value=original, injected_value=format_value(row[stream.ingest_time]),
                                   notes=notes, row=row))
    short = Shortfall(rule.id, rule.defect_id, count, len(entries), "not enough events old enough to be late")
    return entries, short if len(entries) < count else None


def missing_batch(stream, rule, rng, new_event):
    """Applied last: the batch is never delivered."""
    n = stream.check_batch(rule.target["batch"])
    lost = len(stream.batches[n])
    stream.batches[n] = []
    start, end = (format_temporal(stream.window_start(i), "timestamp") for i in (n, n + 1))
    notes = f"batch {n} ({start} to {end}) not delivered; {lost} events lost"
    return [stream.batch_entry(rule, "bad", "checkpoint_continuity", n, notes=notes)], None


# Applied in this order. Schema drift comes after these (drift.py) and the missing batch last.
BATCH = {"VOLUME_SPIKE": volume_spike, "TIMESTAMP_GAP": timestamp_gap, "DISTRIBUTION_SHIFT": distribution_shift,
         "DUPLICATE_RECORD": redelivery, "LATE_OR_OUT_OF_ORDER_EVENT": late_event, "MISSING_BATCH": missing_batch}
DELIVERY_DEFECTS = set(BATCH) | {"SCHEMA_DRIFT"}
