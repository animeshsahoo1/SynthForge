"""INCONSISTENT_FIELD_COMBINATION: break one schema rule while every field stays valid."""
from ...adapters import rules
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_field
from ..base import Defect
from ..registry import register


def children_of(schema, rule, parent, rows) -> list:
    if rule["type"] != "derived_sum":
        return []
    rel = schema.relationship(rule["relationship"])
    key = tuple(parent.get(k) for k in rel.parent_key)
    return [r for r in rows[rel.child] if tuple(r.get(k) for k in rel.child_key) == key]


def child_index(ctx, rule, parent) -> list:
    """Same as children_of, indexed once so eligibility stays linear on large data."""
    if rule["type"] != "derived_sum":
        return []
    rel = ctx.schema.relationship(rule["relationship"])
    cache = ctx.cache.setdefault("children", {})
    if rel.relationship_id not in cache:
        index = cache[rel.relationship_id] = {}
        for row in ctx.originals[rel.child]:
            index.setdefault(tuple(row.get(k) for k in rel.child_key), []).append(row)
    return cache[rel.relationship_id].get(tuple(parent.get(k) for k in rel.parent_key), [])


@register
class InconsistentCombination(Defect):
    defect_id = "INCONSISTENT_FIELD_COMBINATION"
    scope = "rule"

    def expected_check(self, planned, schema):
        return f"rule:{planned.rule}"

    def _violation(self, ctx, planned, row):
        rule = ctx.schema.rule(planned.rule)
        entity = ctx.schema.entity(planned.entity)
        others = [r for r in ctx.schema.rules if r["entity"] == entity.name and r["type"] != "derived_sum"]
        return rules.violate(rule, row, entity, ctx.schema, ctx.rng("rule", planned.rule_id, planned.index),
                             child_index(ctx, rule, row), others)

    def is_eligible(self, ctx, planned, row) -> bool:
        return self._violation(ctx, planned, row) is not None

    def apply(self, ctx, planned) -> list:
        row, entity = ctx.row(planned), ctx.schema.entity(planned.entity)
        change = self._violation(ctx, planned, row)
        if change is None:
            raise ValueError(f"{planned.rule_id}: rule {planned.rule} cannot be broken on row {planned.index}")
        name, value = change
        f = entity.field(name)
        ref, original = record_ref(row, entity), format_field(row, name, f)
        row[name] = value
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name,
                            self.expected_check(planned, ctx.schema), record_ref=ref, field=name,
                            original_value=original, injected_value=format_field(row, name, f),
                            notes=ctx.schema.rule(planned.rule).get("description", ""), row=row)]
