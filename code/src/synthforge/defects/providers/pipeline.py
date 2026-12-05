"""Pipeline mode: clean events become batches; batch defects act on batches, the shared defects on events.

Order: anomalies on batches, re-deliveries and late events, schema drift, row defects, missing batch, then
arrival order, partitions and checkpoints.
"""
import copy
from dataclasses import dataclass, field

from .. import engine
from ..adapters.config import DefectRule
from ..adapters.schema import Schema
from ..defects.batch import BATCH, DELIVERY_DEFECTS, Stream, drift, targets
from ..fields import format_temporal, time_key
from ..planner import autotarget
from ..planner.profile import clean as clean_profile
from ..planner.allocate import Shortfall, allocate
from ..planner.select import select
from .. import apply as row_apply

APART = {"MISSING_BATCH", "TIMESTAMP_GAP"}  # defects on batches that must not sit next to each other
ORDER = ("VOLUME_SPIKE", "TIMESTAMP_GAP", "DISTRIBUTION_SHIFT", "DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT")


@dataclass
class PipelineResult:
    partitions: dict  # path -> rows in arrival order
    checkpoints: list
    ledger: list
    shortfalls: list
    config: object  # the config actually used
    next_entity: object = None  # entity of the drifted records
    suggested_checks: list = field(default_factory=list)  # anomaly_checks the refused anomalies would need


def _is_delivery(rule) -> bool:
    if rule.defect_id == "DUPLICATE_RECORD":
        return "to_batch" in rule.target
    return rule.defect_id in DELIVERY_DEFECTS


def _profile_rules(stream, ctx, config, profile, total) -> tuple:
    """Defect rules for a config that only names a profile."""
    suggested = [s["defect_id"] for s in profile.get("suggested_defects", [])]
    last = len(stream.batches) - 1
    if last < 7:
        return [], [Shortfall("AUTO", d, 1, 0, "need at least 8 batches to place batch defects")
                    for d in suggested if d in DELIVERY_DEFECTS]
    rng = ctx.rng("auto-batches")
    drifting = "SCHEMA_DRIFT" in suggested
    free = list(range(3, last - 1 if drifting else last + 1))
    rng.shuffle(free)
    count = max(1, round(total * profile.get("quality_mix", {}).get("bad_pct", 1) / 200))
    rules, shortfalls = [], []
    for defect in suggested:
        if defect not in DELIVERY_DEFECTS:
            continue
        number = f"AUTOB{len(rules) + 1:02d}"
        if defect == "SCHEMA_DRIFT":
            rules.append(DefectRule(number, defect, {"from_batch": last - 1}))
            continue
        if not free:
            shortfalls.append(Shortfall("AUTO", defect, 1, 0, "no free batch left"))
            continue
        batch = free.pop()
        if defect in APART:  # a gap right next to a missing batch cannot be told from it: keep them apart
            free = [b for b in free if abs(b - batch) > 1]
        if defect == "DUPLICATE_RECORD":
            rules.append(DefectRule(number, defect, {"to_batch": batch}, count=count))
        elif defect == "LATE_OR_OUT_OF_ORDER_EVENT":
            rules.append(DefectRule(number, defect, {"to_batch": batch}, count=count))
        elif defect == "DISTRIBUTION_SHIFT":
            watched = next((c.get("field") for c in config.anomaly_checks if c.get("check") == "distribution_drift"), None)
            numeric = watched or next((f.name for f in stream.entity.fields if f.type == "decimal"), None) or \
                next((f.name for f in stream.entity.fields if f.type == "integer"), None)
            if numeric:
                rules.append(DefectRule(number, defect, {"batch": batch, "field": numeric}))
            else:
                shortfalls.append(Shortfall("AUTO", defect, 1, 0, "no numeric field"))
        else:
            rules.append(DefectRule(number, defect, {"batch": batch}))
    return rules, shortfalls


def run(schema, config, catalog: dict, events: list, profile: dict, new_event=None, next_schema=None,
        pack_id: str | None = None) -> PipelineResult:
    """events: clean events. new_event(batch, i) -> clean event, for spikes. next_schema: the drift target."""
    profile = clean_profile(profile)
    entity = next((e for e in schema.entities if e.stream), None)
    if entity is None:
        raise ValueError("pipeline mode needs an entity with stream metadata")
    events = copy.deepcopy(events)
    stream = Stream(entity, config.raw["pipeline"], events)
    ctx = engine._context(schema, config, catalog, {entity.name: events})
    shortfalls: list = []

    config = copy.copy(config)
    if autotarget.needed(config):
        batch_rules, missing = _profile_rules(stream, ctx, config, profile, len(events))
        shortfalls += missing
        row_profile = {**profile, "suggested_defects": [
            s for s in profile.get("suggested_defects", [])
            if s["defect_id"] not in DELIVERY_DEFECTS]}
        expanded, extra = autotarget.expand(ctx, row_profile)
        shortfalls += extra
        config.defects = batch_rules + expanded.defects

    def drift_target(rule):
        """(entity, version) of the schema the stream drifts to."""
        if next_schema is not None:
            return next_schema.entity(entity.name), next_schema.schema_version
        if "to_schema" in rule.params:
            raise ValueError(f"{rule.id}: pass next_schema, loaded from {rule.params['to_schema']}")
        return (drift.derive_entity(entity, schema.rules, schema.schema_version),
                drift.next_version(schema.schema_version))

    first_drift = next((r for r in config.defects if r.defect_id == "SCHEMA_DRIFT"), None)
    config.defects, refused, suggested_checks = targets.check(
        stream, config.defects, catalog, drift_target(first_drift)[0] if first_drift else None,
        lambda rule_id: ctx.rng("target", rule_id), config.anomaly_checks)
    shortfalls += refused
    delivery = [r for r in config.defects if _is_delivery(r)]
    row_rules = [r for r in config.defects if not _is_delivery(r)]

    batch_entries, delivery_entries = [], []
    missing_rules = [r for r in delivery if r.defect_id == "MISSING_BATCH"]
    stream.missing = {r.target["batch"] for r in missing_rules}
    stream.drift_from = next((r.target["from_batch"] for r in delivery if r.defect_id == "SCHEMA_DRIFT"), None)
    for defect in ORDER:
        for rule in (r for r in delivery if r.defect_id == defect):
            made, short = BATCH[defect](stream, rule, ctx.rng("batch", rule.id), new_event)
            shortfalls += [short] if short else []
            (batch_entries if made and made[0].row is None else delivery_entries).extend(made)

    drift_entries, next_entity = [], None
    for rule in (r for r in delivery if r.defect_id == "SCHEMA_DRIFT"):
        next_entity, version = drift_target(rule)
        drift_entries += drift.apply(stream, rule, next_entity, version, ctx.rng("drift", rule.id))

    row_entries, row_short = _row_defects(schema, config, catalog, stream, row_rules, profile)
    shortfalls += row_short

    for rule in missing_rules:
        made, _ = BATCH["MISSING_BATCH"](stream, rule, ctx.rng("batch", rule.id), new_event)
        batch_entries = made + batch_entries

    partitions, checkpoints, position = {}, [], {}
    for n, batch in enumerate(stream.batches):
        if n in stream.missing:
            continue
        rows = sorted(batch, key=lambda r: (time_key(r.get(stream.ingest_time)), str(r.get(entity.primary_key[0]))))
        path = stream.partition(n)
        partitions[path] = rows
        position.update((id(r), f"{path}:{i}") for i, r in enumerate(rows, 1))
        for i, row in enumerate(rows, 1):  # internal tags (build plan): the generator's are replaced by delivery facts
            row["_batch"], row["_position"], row["_row_id"] = n, i, f"{path}:{i}"
        checkpoints.append({"checkpoint_id": stream.checkpoint_id(n), "stream": stream.name,
                            "window_start": format_temporal(stream.window_start(n), "timestamp"),
                            "window_end": format_temporal(stream.window_start(n + 1), "timestamp"),
                            "record_count": len(rows), "file": path})

    order = {r.id: i for i, r in enumerate(config.defects)}
    rowwise = sorted(delivery_entries + row_entries, key=lambda e: (order.get(e.config_rule_id, 0),
                                                                    position[id(e.row)]))
    ledger = batch_entries + rowwise + sorted(drift_entries, key=lambda e: position[id(e.row)])
    for number, entry in enumerate(ledger, 1):
        if entry.row is not None:
            entry.record_position = position[id(entry.row)]
        entry.ledger_id = f"L{number:04d}"
        entry.pack_id = pack_id or config.config_id
    return PipelineResult(partitions, checkpoints, ledger, shortfalls, config, next_entity, suggested_checks)


def _row_defects(schema: Schema, config, catalog, stream, row_rules, profile):
    """The shared value and rule defects, restricted to delivered, untouched events of the listed batches."""
    if not row_rules:
        return [], []
    name = stream.entity.name
    flat = [row for n, batch in enumerate(stream.batches) if n not in stream.missing for row in batch]
    batch_of = {id(row): n for n, batch in enumerate(stream.batches) for row in batch}
    part = copy.copy(config)
    part.defects, part.boundary_cases = row_rules, []
    ctx = engine._context(schema, part, catalog, {})
    ctx.rows = {name: flat}
    ctx.originals = {name: list(flat)}
    shortfalls = []
    supported = []
    for rule in row_rules:
        if rule.defect_id in ("DUPLICATE_RECORD", "DUPLICATE_KEY", "ORPHAN_RECORD", "BROKEN_FOREIGN_KEY"):
            shortfalls.append(Shortfall(rule.id, rule.defect_id, rule.count or 1, 0,
                                        "in a stream, give to_batch for re-delivery; keys are not supported"))
        else:
            supported.append(rule)
    part.defects = supported
    allocation = allocate(schema, part, profile, catalog, ctx.rows)
    allowed = {r.id: set(r.target["batches"]) if "batches" in r.target else None for r in supported}

    def eligible(context, planned, row):
        batches = allowed[planned.rule_id]
        if id(row) in stream.reserved or (batches is not None and batch_of[id(row)] not in batches):
            return False
        if planned.defect_id == "VALUE_OUTLIER" and batch_of[id(row)] in stream.shifted:
            return False  # in a shifted batch the whole distribution moved: no single value stands out there
        return engine._eligible(context, planned, row)

    plan = select(ctx, allocation, eligible, engine._claim)
    entries = row_apply.run(ctx, plan.planned)
    return entries, shortfalls + plan.shortfalls
