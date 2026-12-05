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
from .coverage import limits, open_fields
from .eligibility import reason_never

ENTITY_DEFECTS = {"DUPLICATE_RECORD", "DUPLICATE_KEY"}


def needed(config) -> bool:
    return not config.defects and not config.boundary_cases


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
    elif defect_id == "BOUNDARY_VALUE":
        for _, alternatives in limits(schema, entity):
            yield from alternatives
    else:
        # Foreign keys are left to BROKEN_FOREIGN_KEY (see coverage.open_fields).
        for path, _ in open_fields(schema, entity):
            yield {"entity": entity.name, "field": path}, {}


def usable(ctx, rule: DefectRule, entity: str) -> bool:
    """Can at least one clean row take this rule?"""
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
                name = target.get("field")
                # an unreadable event time cannot make an event look late, so that one defect may sit on it
                unreadable = defect_id == "MALFORMED_DATE" and entity.stream and name == entity.stream["event_time_field"]
                if name in keys_of_delivery and not unreadable:
                    continue
                rule = DefectRule("AUTO", defect_id, target, weight=weight, params={**params, **extra})
                if usable(ctx, rule, entity.name):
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
