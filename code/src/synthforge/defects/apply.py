"""Apply order: boundary and anomaly rows, then recalculate derived fields, then bad defects.

Valid cases therefore stay valid, and bad defects are never "repaired".
"""
from .adapters import rules
from .defects import get
from .defects.rule.inconsistent import child_index
from .ledger import record_ref


def _parent_of(ctx, rel, child: dict):
    """The parent row of a child, through an index built once."""
    cache = ctx.cache.setdefault("parents", {})
    if rel.relationship_id not in cache:
        cache[rel.relationship_id] = {tuple(r.get(k) for k in rel.parent_key): r for r in ctx.originals[rel.parent]}
    return cache[rel.relationship_id].get(tuple(child.get(k) for k in rel.child_key))


def recalculate(ctx, entity_name: str, row: dict) -> str:
    """Restore derived values that depend on a changed row. Returns a ledger note, or ''.

    Only used before bad defects, so no row has been added or removed yet.
    """
    schema = ctx.schema
    entity = schema.entity(entity_name)
    changed = []
    for rule in schema.rules:
        if rule["entity"] == entity_name and rules.enforce(rule, row, entity, schema, child_index(ctx, rule, row)):
            changed.append(rule["target"])
    for rule in schema.rules:
        if rule["type"] != "derived_sum":
            continue
        rel = schema.relationship(rule["relationship"])
        if rel.child != entity_name:
            continue
        parent, parent_entity = _parent_of(ctx, rel, row), schema.entity(rel.parent)
        if parent is not None and rules.enforce(rule, parent, parent_entity, schema, child_index(ctx, rule, parent)):
            changed.append(f"the {rule['target']} of {rel.parent} {record_ref(parent, parent_entity)}")
    return f"{' and '.join(changed)} recalculated" if changed else ""


def run(ctx, planned: list) -> list:
    """Apply every planned defect and return unordered ledger entries."""
    entries = []
    valid = [p for p in planned if get(p.defect_id).case_class != "bad"]
    for p in valid:
        made = get(p.defect_id).apply(ctx, p)
        note = recalculate(ctx, p.entity, made[0].row)
        if note:
            made[0].notes = f"{made[0].notes}; {note}"
        entries += made
    for p in planned:
        if get(p.defect_id).case_class == "bad":
            entries += get(p.defect_id).apply(ctx, p)
    return entries
