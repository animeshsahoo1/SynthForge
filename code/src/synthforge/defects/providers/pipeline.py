"""Pipeline mode: clean events become batches; batch defects act on batches, the shared defects on events.

Order: anomalies on batches, re-deliveries and late events, schema drift, row defects, missing batch, then
arrival order, partitions and checkpoints.
"""
import copy
from dataclasses import dataclass, field

from .. import engine
from ..adapters.config import DefectRule
from ..adapters.schema import Schema
from ..defects.batch import BATCH, DELIVERY_DEFECTS, Stream, checks, drift, targets
from ..fields import format_temporal, time_key
from ..planner import autotarget
from ..planner.profile import clean as clean_profile
from ..planner.allocate import Shortfall, allocate
from ..planner.select import select
from .. import apply as row_apply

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
    return rule.defect_id in DELIVERY_DEFECTS


def _share(config, entity: str, profile: dict, case_class: str) -> float:
    """The bad or anomaly percentage that applies to the stream: entity, else dataset, else profile."""
    key = f"{case_class}_pct"
    mix = config.quality_mix or {}
    for scope in ((mix.get("entities") or {}).get(entity), mix.get("dataset"), profile.get("quality_mix")):
        if isinstance(scope, dict) and isinstance(scope.get(key), (int, float)):
            return scope[key]
    return 1


def _profile_rules(stream, ctx, config, profile, total) -> tuple:
    """Batch defect rules for a config that only names a profile. Their batches are chosen with the other rules."""
    rules, shortfalls = [], []
    profile_mix = profile.get("quality_mix") or {}
    for suggestion in profile.get("suggested_defects", []):
        defect = suggestion["defect_id"]
        if defect not in DELIVERY_DEFECTS:
            continue
        case_class = ctx.catalog[defect].case_class
        # A share the profile has and the config lowers to 0 switches these off. A profile whose own share is 0 but
        # still suggests the defect (schema drift) means it as a condition of the stream, so it stays.
        if _share(config, stream.entity.name, profile, case_class) <= 0 < profile_mix.get(f"{case_class}_pct", 0):
            shortfalls.append(Shortfall("AUTO", defect, 1, 0, f"the config sets the {case_class} share to 0"))
            continue
        rule = DefectRule(f"AUTOB{len(rules) + 1:02d}", defect, {})
        if defect in ("DUPLICATE_RECORD", "LATE_OR_OUT_OF_ORDER_EVENT"):  # together they make up the bad share
            rule.count = max(1, round(total * _share(config, stream.entity.name, profile, "bad") / 200))
        rules.append(rule)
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
    shortfalls += checks.clean_pauses(config.anomaly_checks, stream)
    config.defects, refused, suggested_checks = targets.check(
        stream, config.defects, catalog, drift_target(first_drift)[0] if first_drift else None,
        lambda rule_id: ctx.rng("target", rule_id), config.anomaly_checks)
    shortfalls += refused
    config.boundary_cases, refused = targets.boundaries(stream, config.boundary_cases, schema.rules)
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
    """The shared value and rule defects and the boundary cases, on delivered, untouched events of the listed
    batches."""
    if not row_rules and not config.boundary_cases:
        return [], []
    name = stream.entity.name
    flat = [row for n, batch in enumerate(stream.batches) if n not in stream.missing for row in batch]
    batch_of = {id(row): n for n, batch in enumerate(stream.batches) for row in batch}
    part = copy.copy(config)
    part.defects = row_rules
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
    allowed = {r.id: set(r.target["batches"]) if "batches" in r.target else None
               for r in supported + part.boundary_cases}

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
