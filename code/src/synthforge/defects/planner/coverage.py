"""Every limit a schema declares, and one boundary case for each that clean rows can take.

A limit is a field bound (value, length, item count) or the edge of a rule. A rule edge on two fields has one
alternative per field; the first that works covers it. A limit no row can take is reported with the reason.
"""
from ..adapters.config import DefectRule
from ..defects import get
from ..defects.base import Planned
from .allocate import Shortfall
from .eligibility import protected_fields, reason_never

BOUNDS = {"integer": ("min", "max"), "decimal": ("min", "max"), "date": ("min", "max"),
          "timestamp": ("min", "max"), "string": ("min_length", "max_length"),
          "text": ("min_length", "max_length"), "email": ("min_length", "max_length"),
          "url": ("min_length", "max_length"), "array": ("min_items", "max_items")}


def paths(fields, prefix=""):
    for f in fields:
        if f.type == "object":
            yield from paths(f.fields, f"{prefix}{f.name}.")
        else:
            yield f"{prefix}{f.name}", f


def open_fields(schema, entity):
    """(path, field) a value may be placed on: keys and foreign keys are left alone."""
    keys = set(entity.primary_key) | protected_fields(schema, entity.name)
    # A value on a foreign key would also fail referential integrity unless the validator reports the root cause only.
    keys.update(k for r in schema.relationships if r.child == entity.name for k in r.child_key)
    return [(path, f) for path, f in paths(entity.fields) if path not in keys]


def limits(schema, entity):
    """(name, [(target, params), ...]) for each limit of one entity."""
    fields = open_fields(schema, entity)
    for path, f in fields:
        for side in BOUNDS.get(f.type, ()):
            if getattr(f, side) is not None:
                yield f"{path} {side}", [({"entity": entity.name, "field": path}, {"side": side})]
    names = {path for path, _ in fields}
    for rule in schema.rules:
        if rule["entity"] != entity.name:
            continue
        edge = {"side": "rule_edge", "rule": rule["rule_id"]}
        if rule["type"] in ("min_age", "compare"):
            involved = [rule["field"]] if rule["type"] == "min_age" else [rule["left"], rule["right"]]
            targets = [({"entity": entity.name, "field": n}, dict(edge)) for n in involved if n in names]
            if targets:
                yield f"{rule['rule_id']} edge", targets
        elif rule["type"] == "conditional_required" and rule["field"] in names:
            for case in ("required", "empty"):
                yield f"{rule['rule_id']} {case}", [({"entity": entity.name, "field": rule["field"]},
                                                     {**edge, "case": case})]


def planned_for(rule: DefectRule, entity: str) -> Planned:
    return Planned(rule.id, rule.defect_id, entity, field=rule.target.get("field"), params=dict(rule.params),
                   rule=rule.params.get("rule"), side=rule.params.get("side"))


def _blocker(ctx, rule: DefectRule, entity: str):
    """None if some clean row can take the case, else why none can."""
    planned = planned_for(rule, entity)
    never = reason_never(ctx.schema, ctx.config, planned)
    if never:
        return never
    defect = get(rule.defect_id)
    reason = None
    for index, row in enumerate(ctx.originals[entity]):
        planned.index = index
        if defect.is_eligible(ctx, planned, row):
            return None
        reason = reason or defect.blocker(ctx, planned, row)
    return reason or "no clean row can take it"


def reach(ctx):
    """(entity name, limit name, boundary rule or None, reason when None) for every limit."""
    number = 0
    for entity in ctx.schema.entities:
        if not ctx.originals.get(entity.name):
            continue
        for name, alternatives in limits(ctx.schema, entity):
            reasons = []
            for target, params in alternatives:
                rule = DefectRule(f"BVA{number + 1:03d}", "BOUNDARY_VALUE", target, params=params)
                reason = _blocker(ctx, rule, entity.name)
                if reason is None:
                    number += 1
                    yield entity.name, name, rule, ""
                    break
                reasons.append(f"{target['field']}: {reason}")
            else:
                yield entity.name, name, None, "; ".join(reasons)


def unreachable(entity: str, name: str, reason: str) -> Shortfall:
    return Shortfall("BVA", "BOUNDARY_VALUE", 1, 0, f"{entity} {name} unreachable ({reason})")


def boundary_cases(ctx) -> tuple:
    """(boundary rules, one per reachable limit; shortfalls for the limits no row can take)."""
    cases, missing = [], []
    for entity, name, rule, reason in reach(ctx):
        if rule:
            cases.append(rule)
        else:
            missing.append(unreachable(entity, name, reason))
    return cases, missing
