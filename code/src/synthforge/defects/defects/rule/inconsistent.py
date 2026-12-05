"""INCONSISTENT_FIELD_COMBINATION: break one schema rule while every field stays valid."""
from ...adapters import rules
from ...fields import problem, value_at
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_field
from ..base import Defect
from ..registry import register


def child_index(ctx, rule, parent) -> list:
    """Child rows of a derived-sum parent, indexed once so the engine stays linear on large data."""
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
        if planned.params.get("case") == "empty":
            return self._fill(ctx, rule, entity, row, others)
        return rules.violate(rule, row, entity, ctx.schema, ctx.rng("rule", planned.rule_id, planned.index),
                             child_index(ctx, rule, row), others, planned.params.get("just_outside", False))

    @staticmethod
    def _fill(ctx, rule, entity, row, others):
        """A "must be empty" condition is broken by putting a valid value where none belongs."""
        if rule["type"] != "conditional_required" or rule.get("otherwise") != "must_be_empty":
            return None
        name = rule["field"]
        f = entity.field(name)
        if rules.applies(rule, row) or value_at(row, name) is not None or f.unique:
            return None
        cache = ctx.cache.setdefault("sample", {})
        if (entity.name, name) not in cache:  # a valid value another record already holds
            held = (value_at(r, name) for r in ctx.originals[entity.name])
            cache[entity.name, name] = next((v for v in held if v is not None and not problem(v, f)), None)
        value = cache[entity.name, name]
        trial = {**row, name: value}
        if value is None or not rules.check(rule, row, entity, ctx.schema) or rules.check(rule, trial, entity, ctx.schema):
            return None
        if not all(rules.check(o, trial, entity, ctx.schema) for o in others if o["rule_id"] != rule["rule_id"]):
            return None
        return name, value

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
