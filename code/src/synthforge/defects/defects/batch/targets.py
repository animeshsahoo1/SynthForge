"""Which pipeline rules can be applied to this stream, and why the others cannot.

Rules that name a batch outside the stream, that another batch condition would hide, or that no check of the config
could find, become shortfalls with a reason. A rule that names no batch gets a free one chosen for it.
"""
import dataclasses

from ...planner.allocate import Shortfall
from . import checks, drift

# the target key that says where each batch defect acts
KEY = {"MISSING_BATCH": "batch", "VOLUME_SPIKE": "batch", "TIMESTAMP_GAP": "batch", "DISTRIBUTION_SHIFT": "batch",
       "SCHEMA_DRIFT": "from_batch", "DUPLICATE_RECORD": "to_batch", "LATE_OR_OUT_OF_ORDER_EVENT": "to_batch"}
ONCE_PER_BATCH = ("MISSING_BATCH", "VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT")
DELIVERED_TO = ("DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT")
NO_KEYS = ("DUPLICATE_KEY", "ORPHAN_RECORD", "BROKEN_FOREIGN_KEY")
MEDIAN_BASED = ("VOLUME_SPIKE", "DISTRIBUTION_SHIFT")  # found against the median batch: they must stay the minority


class _Refused(Exception):
    pass


def _whole(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _batch(value, count: int, key: str) -> int:
    if not _whole(value) or not 0 <= value < count:
        raise _Refused(f"target.{key} {value!r} is not a batch of this stream (0..{count - 1})")
    return value


def _listed(rule, key: str, count: int) -> dict:
    """The rule's target with the list of batches cut to those that exist; refused when none of them does."""
    wanted = rule.target.get(key)
    if wanted is None:
        return dict(rule.target)
    kept = [b for b in wanted if _whole(b) and 0 <= b < count]
    if not kept:
        raise _Refused(f"target.{key} names no batch of this stream (0..{count - 1})")
    return {**rule.target, key: kept}


def _gap_in_batches(stream) -> int:
    """How many batches back a source must be for its event to be certainly late."""
    return int(stream.lateness / stream.length) + 1


def _named(rule):
    key = KEY.get(rule.defect_id)
    return None if key is None else rule.target.get(key, rule.params.get(key) if rule.defect_id in DELIVERED_TO else None)


def _preferred(free: list, near: set) -> list:
    """Of the possible batches: clear of the others and past the first hours (they feed re-deliveries), if any are."""
    for wanted in (lambda b: b not in near and b >= 3, lambda b: b not in near and b > 0, lambda b: b not in near):
        found = [b for b in free if wanted(b)]
        if found:
            return found
    return free


class _State:
    def __init__(self, stream, rules):
        self.stream, self.count = stream, len(stream.batches)
        self.missing, self.taken = set(), set()
        self.drift_from, self.renamed = None, set()
        self.claimed = {_named(r) for r in rules if _whole(_named(r))}  # batches some rule asks for by number
        self.shift_batches = [_named(r) for r in rules if r.defect_id == "DISTRIBUTION_SHIFT" and _whole(_named(r))]

    def gaps(self):
        return {n for name, n in self.taken if name == "TIMESTAMP_GAP"}

    def with_field(self, field) -> list:
        """Delivered batches whose events still carry the field."""
        end = self.drift_from if self.drift_from is not None and field in self.renamed else self.count
        return [n for n in range(end) if n not in self.missing]

    def choose(self, rule, target: dict, rng) -> int:
        """A free batch for a rule that names none."""
        name, count = rule.defect_id, self.count
        if name == "SCHEMA_DRIFT":
            first = max([count - 2, 1] + [b + 1 for b in self.shift_batches])
            if first >= count:
                raise _Refused("no batch is left to drift from after the shifted batches")
            return first
        end = count if self.drift_from is None else self.drift_from
        if name in DELIVERED_TO:
            late = name == "LATE_OR_OUT_OF_ORDER_EVENT"
            sources = target.get("from_batches")
            # without named sources a late event needs one whole batch more, to have a source far enough back
            first = _gap_in_batches(self.stream) + (0 if sources else 1) if late else 1
            after = []
            if sources:
                first = max(first, min(sources) + (_gap_in_batches(self.stream) if late else 1))
                after = [b for b in range(max(sources) + 1, end) if b >= first and b not in self.missing]
            free = after or [b for b in range(first, end) if b not in self.missing]
            if not free:
                raise _Refused(f"no later batch is free to deliver into (the stream has {count})")
            return rng.choice(_preferred(free, self.claimed))
        free = [b for b in range(count) if b not in self.missing and (name, b) not in self.taken]
        near = set(self.claimed)
        if name == "TIMESTAMP_GAP":
            free = [b for b in free if b > 0 and b - 1 not in self.missing]
            near |= {b + 1 for b in self.missing} | {b - 1 for b in self.missing}
        if name == "DISTRIBUTION_SHIFT":
            free = [b for b in free if b in self.with_field(target.get("field"))]
        if name == "MISSING_BATCH":
            free = [b for b in free if b + 1 not in self.gaps()]
            near |= self.gaps() | {b - 1 for b in self.claimed}
        if not free:
            raise _Refused(f"no free batch is left (the stream has {count})")
        return rng.choice(_preferred(free, near))


def boundaries(stream, cases: list, schema_rules: list) -> tuple:
    """(boundary cases that can be planted on single events, shortfalls).

    A boundary event stays where it was delivered, so nothing may change when it happened or how it was delivered.
    An edge of a rule between the two times is reached by moving the arrival time.
    """
    fixed = {stream.event_time, stream.checkpoint, stream.version}
    accepted, shortfalls = [], []
    for case in cases:
        try:
            entity = case.target.get("entity", stream.entity.name)
            if entity != stream.entity.name:
                raise _Refused(f"boundary cases apply to the stream's events ({stream.entity.name}) only")
            target = {**_listed(case, "batches", len(stream.batches)), "entity": entity}
            rule_id = target.get("rule") or case.params.get("rule")
            rule = next((r for r in schema_rules if r["rule_id"] == rule_id), None)
            if rule and "field" not in target and stream.ingest_time in (rule.get("left"), rule.get("right")):
                target["field"] = stream.ingest_time
            if target.get("field") in fixed:
                raise _Refused(f"a value on {target['field']} would move the event or change how it was delivered")
            accepted.append(dataclasses.replace(case, target=target))
        except _Refused as reason:
            shortfalls.append(Shortfall(case.id, case.defect_id, 1, 0, str(reason)))
    return accepted, shortfalls


def check(stream, rules: list, catalog: dict, next_entity, rng_for, anomaly_checks=()) -> tuple:
    """(rules that can be applied, shortfalls, checks the config would need).

    ``next_entity``: the shape after drift; ``rng_for(rule id)``; ``anomaly_checks``: the config's list.
    """
    state = _State(stream, rules)
    by_check = checks.index(anomaly_checks)
    accepted, shortfalls, wanted = {}, [], {}

    def order(pair):
        index, rule = pair
        rank = {"MISSING_BATCH": 0, "SCHEMA_DRIFT": 1}.get(rule.defect_id, 2)
        chosen_later = rule.defect_id in KEY and _named(rule) is None  # after every batch asked for by number
        return (chosen_later, rank, index)

    for index, rule in sorted(enumerate(rules), key=order):
        name = rule.defect_id
        try:
            if name not in catalog:
                raise _Refused(f"{name!r} is not a defect in the catalog")
            if name in NO_KEYS:
                raise _Refused("keys and relationships are not supported in a stream")
            if name not in KEY:  # a defect on single events
                target = _listed(rule, "batches", state.count)
                if name == "VALUE_OUTLIER":
                    checks.outlier(by_check, stream.entity.name, target.get("field"), wanted)
                accepted[index] = dataclasses.replace(rule, target=target)
                continue
            key, params = KEY[name], dict(rule.params)
            target = _listed(rule, "from_batches", state.count) if name in DELIVERED_TO else dict(rule.target)
            if name == "LATE_OR_OUT_OF_ORDER_EVENT":
                checks.lateness(stream)
            if name == "DUPLICATE_RECORD" and state.drift_from is not None and "from_batches" in target:
                # an event of the new shape re-sent later would not match its original after conversion
                target["from_batches"] = [b for b in target["from_batches"] if b < state.drift_from]
                if not target["from_batches"]:
                    raise _Refused("re-delivery is taken from batches before the schema drift")
            if key not in target and name in DELIVERED_TO and key in params:
                target[key] = params[key]
            if name == "VOLUME_SPIKE":
                params = checks.spike(by_check, params, wanted)
            elif name == "TIMESTAMP_GAP":
                params = checks.gap(by_check, stream, params, wanted)
            elif name == "DISTRIBUTION_SHIFT":
                target = checks.shift(by_check, stream.entity, target, wanted)
            if target.get(key) is None:
                target[key] = state.choose(rule, target, rng_for(rule.id))
            n = _batch(target[key], state.count, key)
            _fits(state, name, n, target)
            if name == "SCHEMA_DRIFT":
                state.drift_from = n
                if next_entity is not None:
                    names = drift.mapping(stream.entity, next_entity)
                    kept = {new for new, (old, _) in names.items() if new == old}
                    state.renamed = {f.name for f in stream.entity.fields} - kept
            state.taken.add((name, n))
            state.claimed.add(n)
            if name == "MISSING_BATCH":
                state.missing.add(n)
            accepted[index] = dataclasses.replace(rule, target=target, params=params)
        except (_Refused, checks.Undetectable) as reason:
            shortfalls.append(Shortfall(rule.id, rule.defect_id, rule.count or 1, 0, str(reason)))
    stream.renamed = state.renamed
    stream.checks = by_check
    return [accepted[i] for i in sorted(accepted)], shortfalls, list(wanted.values())


def _fits(state, name: str, n: int, target: dict) -> None:
    """Refuse a batch where the defect could not be seen."""
    if name == "SCHEMA_DRIFT" and state.drift_from is not None:
        raise _Refused("a stream drifts once: another SCHEMA_DRIFT rule is already planned")
    if name in ONCE_PER_BATCH and (name, n) in state.taken:
        raise _Refused(f"{name} is already planned for batch {n}")
    if name not in ("MISSING_BATCH", "SCHEMA_DRIFT") and n in state.missing:
        raise _Refused(f"batch {n} is never delivered (MISSING_BATCH), so this could not be seen")
    if name == "MISSING_BATCH" and n + 1 in state.gaps():
        raise _Refused(f"batch {n + 1} has a timestamp gap, which could not be told from this missing batch")
    if name == "TIMESTAMP_GAP":
        if n == 0:
            raise _Refused("batch 0 has no batch before it, so a gap at its start cannot be seen")
        if n - 1 in state.missing:
            raise _Refused(f"batch {n - 1} is missing: a gap right after it cannot be told from the missing batch")
    delivered = [b for b in range(state.count) if b not in state.missing]
    if name == "DISTRIBUTION_SHIFT":
        field = target["field"]
        delivered = state.with_field(field)
        if n not in delivered:
            raise _Refused(f"{field} is renamed or dropped by the schema drift from batch {state.drift_from}")
    if name in MEDIAN_BASED:
        already = sum(1 for other, _ in state.taken if other == name)
        if 2 * (already + 1) >= len(delivered):
            raise _Refused(f"found against the median batch: with {len(delivered)} usable batches, "
                           f"at most {max((len(delivered) - 1) // 2, 0)} can carry it")
