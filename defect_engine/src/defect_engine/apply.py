"""Apply order: boundary and anomaly rows, then recalculate derived fields, then bad defects.

Valid cases therefore stay valid, and bad defects are never "repaired".
"""
from .adapters import rules
from .defects import get
from .defects.rule.inconsistent import children_of
from .ledger import record_ref


def recalculate(ctx, entity_name: str, row: dict) -> str:
    """Restore derived values that depend on a changed row. Returns a ledger note, or ''."""
    schema = ctx.schema
    entity = schema.entity(entity_name)
    changed = []
    for rule in schema.rules:
        if rule["entity"] == entity_name and rules.enforce(rule, row, entity, schema,
                                                           children_of(schema, rule, row, ctx.rows)):
            changed.append(rule["target"])
    for rule in schema.rules:
        if rule["type"] != "derived_sum":
            continue
        rel = schema.relationship(rule["relationship"])
        if rel.child != entity_name:
            continue
        parent_entity = schema.entity(rel.parent)
        key = tuple(row.get(k) for k in rel.child_key)
        for parent in ctx.rows[rel.parent]:
            if tuple(parent.get(k) for k in rel.parent_key) == key and \
                    rules.enforce(rule, parent, parent_entity, schema, children_of(schema, rule, parent, ctx.rows)):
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
