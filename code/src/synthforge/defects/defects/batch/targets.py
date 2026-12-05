"""Which pipeline rules can be applied to this stream, and why the others cannot.

Rules that name a batch outside the stream, or that another batch condition would hide, become shortfalls with a reason.
A re-delivery or late-event rule without ``to_batch`` gets a later batch chosen for it.
"""
import dataclasses
from datetime import timedelta

from ...planner.allocate import Shortfall
from . import drift

# the target key that says where each batch defect acts
KEY = {"MISSING_BATCH": "batch", "VOLUME_SPIKE": "batch", "TIMESTAMP_GAP": "batch", "DISTRIBUTION_SHIFT": "batch",
       "SCHEMA_DRIFT": "from_batch", "DUPLICATE_RECORD": "to_batch", "LATE_OR_OUT_OF_ORDER_EVENT": "to_batch"}
ONCE_PER_BATCH = ("MISSING_BATCH", "VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT")
DELIVERED_TO = ("DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT")  # these may get their batch chosen for them
NO_KEYS = ("DUPLICATE_KEY", "ORPHAN_RECORD", "BROKEN_FOREIGN_KEY")


class _Refused(Exception):
    pass


def _batch(value, count: int, key: str) -> int:
    if value is None:
        raise _Refused(f"target.{key} is missing: say which batch")
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value < count:
        raise _Refused(f"target.{key} {value!r} is not a batch of this stream (0..{count - 1})")
    return value


def _listed(rule, key: str, count: int) -> dict:
    """The rule with its list of batches cut to those that exist; refused when none of them does."""
    wanted = rule.target.get(key)
    if wanted is None:
        return rule.target
    kept = [b for b in wanted if isinstance(b, int) and not isinstance(b, bool) and 0 <= b < count]
    if not kept:
        raise _Refused(f"target.{key} names no batch of this stream (0..{count - 1})")
    return {**rule.target, key: kept}


def _gap_in_batches(stream) -> int:
    """How many batches back a source must be for its event to be certainly late."""
    return int(stream.lateness / stream.length) + 1


def _choose(stream, rule, rng, missing: set, drift_from) -> int:
    """A later batch to deliver into: delivered, before any schema drift, preferably after the source batches."""
    count = len(stream.batches)
    first = _gap_in_batches(stream) if rule.defect_id == "LATE_OR_OUT_OF_ORDER_EVENT" else 1
    sources = rule.target.get("from_batches")
    if sources:
        first = max(first, min(sources) + first)
        after = [b for b in range(max(sources) + 1, count) if b >= first]
    else:
        after = []
    end = count if drift_from is None else drift_from
    free = [b for b in (after or range(first, count)) if b not in missing and b < end]
    if not free:
        raise _Refused("no later batch is free to deliver into")
    return rng.choice(free)


def check(stream, rules: list, catalog: dict, next_entity, rng_for) -> tuple:
    """(rules that can be applied, shortfalls). ``next_entity``: the shape after drift; ``rng_for(rule id)``."""
    count = len(stream.batches)
    accepted, shortfalls, taken, missing = {}, [], set(), set()
    drift_from, renamed = None, set()

    def refuse(rule, reason):
        shortfalls.append(Shortfall(rule.id, rule.defect_id, rule.count or 1, 0, reason))

    # missing batches first, then drift: the other rules are judged against them
    rank = {"MISSING_BATCH": 0, "SCHEMA_DRIFT": 1}
    for index, rule in sorted(enumerate(rules), key=lambda pair: (rank.get(pair[1].defect_id, 2), pair[0])):
        name = rule.defect_id
        try:
            if name not in catalog:
                raise _Refused(f"{name!r} is not a defect in the catalog")
            if name in NO_KEYS:
                raise _Refused("keys and relationships are not supported in a stream")
            if name not in KEY:  # a defect on single events
                target = _listed(rule, "batches", count)
                accepted[index] = dataclasses.replace(rule, target=target)
                continue
            key = KEY[name]
            target = dict(rule.target)
            if name in DELIVERED_TO:
                target = dict(_listed(rule, "from_batches", count))
                if key not in target and key in rule.params:
                    target[key] = rule.params[key]
                if name == "DUPLICATE_RECORD" and drift_from is not None and "from_batches" in target:
                    # an event of the new shape re-sent later would not match its original after conversion
                    target["from_batches"] = [b for b in target["from_batches"] if b < drift_from]
                    if not target["from_batches"]:
                        raise _Refused("re-delivery is taken from batches before the schema drift")
                if key not in target:
                    wanted = dataclasses.replace(rule, target=target)
                    target[key] = _choose(stream, wanted, rng_for(rule.id), missing, drift_from)
            n = _batch(target.get(key), count, key)
            if name == "SCHEMA_DRIFT":
                if drift_from is not None:
                    raise _Refused("a stream drifts once: another SCHEMA_DRIFT rule is already planned")
                drift_from = n
                if next_entity is not None:
                    names = drift.mapping(stream.entity, next_entity)
                    renamed = {f.name for f in stream.entity.fields} - {new for new, (old, _) in names.items()
                                                                         if new == old}
            if name in ONCE_PER_BATCH and (name, n) in taken:
                raise _Refused(f"{name} is already planned for batch {n}")
            if name != "MISSING_BATCH" and name != "SCHEMA_DRIFT" and n in missing:
                raise _Refused(f"batch {n} is never delivered (MISSING_BATCH), so this could not be seen")
            if name == "TIMESTAMP_GAP":
                if n == 0:
                    raise _Refused("batch 0 has no batch before it, so a gap at its start cannot be seen")
                if n - 1 in missing:
                    raise _Refused(f"batch {n - 1} is missing: a gap right after it cannot be told from the missing batch")
            if name == "DISTRIBUTION_SHIFT":
                field = target.get("field")
                if field not in {f.name for f in stream.entity.fields}:
                    raise _Refused(f"target.field {field!r} is not a field of {stream.entity.name}")
                if drift_from is not None and n >= drift_from and field in renamed:
                    raise _Refused(f"{field} is renamed or dropped by the schema drift from batch {drift_from}")
            taken.add((name, n))
            if name == "MISSING_BATCH":
                missing.add(n)
            accepted[index] = dataclasses.replace(rule, target=target)
        except _Refused as reason:
            refuse(rule, str(reason))
    return [accepted[i] for i in sorted(accepted)], shortfalls
