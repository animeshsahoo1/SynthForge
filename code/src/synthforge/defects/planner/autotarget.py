"""A config with only a profile: turn the profile's suggested defects into concrete defect rules.

Per entity, each suggested defect gets one seeded target that at least one row can take. Boundary values get one
rule per usable (field, side), since covering many limits is their point. Rule order is shuffled per entity so a
small budget does not always go to the same defects.
"""
import copy

from ..adapters.config import DefectRule
from ..defects import get, registered
from ..defects.base import Planned
from .allocate import Shortfall, _Orphans
from .eligibility import protected_fields, reason_never

ENTITY_DEFECTS = {"DUPLICATE_RECORD", "DUPLICATE_KEY"}
SIDES = {"integer": ("min", "max"), "decimal": ("min", "max"), "date": ("min", "max"), "timestamp": ("min", "max"),
         "string": ("min_length", "max_length"), "text": ("min_length", "max_length"),
         "array": ("min_items", "max_items")}


def needed(config) -> bool:
    return not config.defects and not config.boundary_cases


def _paths(fields, prefix=""):
    for f in fields:
        if f.type == "object":
            yield from _paths(f.fields, f"{prefix}{f.name}.")
        else:
            yield f"{prefix}{f.name}", f


def _targets(schema, entity, defect_id):
    """Possible (target, params) of one defect on one entity."""
    if defect_id in ENTITY_DEFECTS:
        yield {"entity": entity.name}, {}
    elif defect_id == "ORPHAN_RECORD":
        for r in schema.relationships:
            if r.child == entity.name:
                yield {"relationship": r.relationship_id}, {}
    elif defect_id == "BROKEN_FOREIGN_KEY":
        for r in schema.relationships:
            if r.child == entity.name:
                yield {"entity": entity.name, "field": r.child_key[0], "relationship": r.relationship_id}, {}
    elif defect_id == "INCONSISTENT_FIELD_COMBINATION":
        for rule in schema.rules:
            if rule["entity"] == entity.name:
                yield {"entity": entity.name, "rule": rule["rule_id"]}, {}
    else:
        keys = set(entity.primary_key) | protected_fields(schema, entity.name)
        # A value defect on a foreign key would also fail referential integrity unless the validator reports the
        # root cause only, so auto-targeting leaves foreign keys to BROKEN_FOREIGN_KEY.
        keys.update(k for r in schema.relationships if r.child == entity.name for k in r.child_key)
        for path, f in _paths(entity.fields):
            if path in keys:
                continue
            if defect_id != "BOUNDARY_VALUE":
                yield {"entity": entity.name, "field": path}, {}
                continue
            for side in SIDES.get(f.type, ()):
                yield {"entity": entity.name, "field": path}, {"side": side}
            for rule in schema.rules:
                if rule["entity"] == entity.name and rule["type"] in ("min_age", "compare"):
                    yield {"entity": entity.name, "field": path}, {"side": "rule_edge", "rule": rule["rule_id"]}


def _usable(ctx, rule: DefectRule, entity: str) -> bool:
    planned = Planned(rule.id, rule.defect_id, entity, field=rule.target.get("field"), params=dict(rule.params),
                      rule=rule.target.get("rule") or rule.params.get("rule"),
                      relationship=rule.target.get("relationship"), side=rule.params.get("side"))
    if reason_never(ctx.schema, ctx.config, planned):
        return False
    if rule.defect_id == "ORPHAN_RECORD":
        return bool(_Orphans(ctx.schema, ctx.originals, ctx.config.seed, set()).candidates(rule)[1])
    defect = get(rule.defect_id)
    for index, row in enumerate(ctx.originals[entity]):
        planned.index = index
        if defect.is_eligible(ctx, planned, row):
            return True
    return False


def expand(ctx, profile: dict):
    """(config with generated defect rules, shortfalls for suggestions that fit nowhere)."""
    config = copy.copy(ctx.config)
    rules, shortfalls = [], []
    suggested = profile.get("suggested_defects", [])
    placed = set()
    for entity in ctx.schema.entities:
        if not ctx.originals.get(entity.name):
            continue
        # In a stream these describe the delivery itself; a value defect there would look like another defect.
        # The event time counts too: a value on it changes how late the event looks (a boundary value on it made
        # 20 events look late with nothing in the ledger).
        keys_of_delivery = {entity.stream[k] for k in ("checkpoint_field", "schema_version_field",
                                                       "ingest_time_field", "event_time_field")} if entity.stream else set()
        mine = []
        for suggestion in suggested:
            defect_id = suggestion.get("defect_id")
            if defect_id not in registered():
                continue
            params = dict(suggestion.get("params", {}))
            if defect_id == "OUT_OF_RANGE" and profile.get("defect_mode"):
                params.setdefault("mode", profile["defect_mode"])
            weight = suggestion.get("weight", 1)
            weight = weight if isinstance(weight, (int, float)) else 1
            options = list(_targets(ctx.schema, entity, defect_id))
            ctx.rng("auto", entity.name, defect_id).shuffle(options)
            for target, extra in options:
                if target.get("field") in keys_of_delivery:
                    continue
                rule = DefectRule("AUTO", defect_id, target, weight=weight, params={**params, **extra})
                if _usable(ctx, rule, entity.name):
                    mine.append(rule)
                    placed.add(defect_id)
                    if defect_id != "BOUNDARY_VALUE":
                        break
        ctx.rng("auto-order", entity.name).shuffle(mine)
        rules += mine
    for number, rule in enumerate(rules, 1):
        rule.id = f"AUTO{number:03d}"
    for suggestion in suggested:
        defect_id = suggestion.get("defect_id")
        if defect_id not in placed:
            reason = "no compatible target in this schema" if defect_id in registered() else \
                "needs pipeline mode (batch defect)" if defect_id in ctx.catalog else "not a catalog defect id"
            shortfalls.append(Shortfall("AUTO", str(defect_id), 0, 0, reason))
    config.defects = rules
    return config, shortfalls
