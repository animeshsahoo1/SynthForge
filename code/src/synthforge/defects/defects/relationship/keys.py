"""BROKEN_FOREIGN_KEY (the child's key changes) and ORPHAN_RECORD (the parent disappears)."""
import re
import string
import uuid

from ...fields import problem
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_field, format_value
from ...planner.eligibility import structural
from ..base import Defect
from ..registry import register


class RelationshipDefect(Defect):
    scope = "relationship"
    check = "referential_integrity"

    @staticmethod
    def relationship(schema, planned):
        if planned.relationship:
            return schema.relationship(planned.relationship)
        return next((r for r in schema.relationships
                     if r.child == planned.entity and planned.field in r.child_key), None)


@register
class BrokenForeignKey(RelationshipDefect):
    defect_id = "BROKEN_FOREIGN_KEY"

    def is_eligible(self, ctx, planned, row) -> bool:
        return structural(ctx, planned, row) and self._new_key(ctx, planned, row) is not None

    def apply(self, ctx, planned) -> list:
        row, entity = ctx.row(planned), ctx.schema.entity(planned.entity)
        f = entity.field(planned.field)
        new = self._new_key(ctx, planned, row)
        if new is None:
            raise ValueError(f"{planned.rule_id}: no unused key can be built for row {planned.index}")
        ref, original = record_ref(row, entity), format_field(row, planned.field, f)
        row[planned.field] = new
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name, self.check,
                            record_ref=ref, field=planned.field, original_value=original,
                            injected_value=format_value(new, f), row=row)]

    def _new_key(self, ctx, planned, row):
        """A well-formed value that exists neither in the parent nor in another child row."""
        rel = self.relationship(ctx.schema, planned)
        if rel is None:
            return None
        f = ctx.schema.entity(planned.entity).field(planned.field)
        parent_field = rel.parent_key[rel.child_key.index(planned.field)]
        cache = ctx.cache.setdefault("keys", {})
        if (rel.relationship_id, planned.field) not in cache:  # collected once
            used = {r.get(parent_field) for r in ctx.originals[rel.parent]}
            used |= {r.get(planned.field) for r in ctx.originals[planned.entity]}
            cache[rel.relationship_id, planned.field] = used, max((v for v in used if isinstance(v, int)), default=0)
        taken, highest = cache[rel.relationship_id, planned.field]
        rng = ctx.rng("key", planned.rule_id, planned.entity, planned.index)
        current = row[planned.field]
        for _ in range(100):
            if f.type == "uuid":
                value = str(uuid.UUID(int=rng.getrandbits(128), version=4))
            elif f.type == "integer":
                value = highest + rng.randint(1, 1000)
            else:  # same shape: swap letters for letters and digits for digits, keeping any fixed prefix
                keep = len(re.match(r"(?:[A-Za-z]+-)?", current).group()) if f.pattern else 0
                keep = keep if keep and f.pattern.startswith("^" + current[:keep]) else 0
                value = current[:keep] + "".join(
                    rng.choice(string.digits) if c.isdigit() else
                    rng.choice(string.ascii_uppercase) if c.isupper() else
                    rng.choice(string.ascii_lowercase) if c.islower() else c for c in current[keep:])
            if value not in taken and problem(value, f) is None:
                return value
        return None


@register
class OrphanRecord(RelationshipDefect):
    defect_id = "ORPHAN_RECORD"

    def is_eligible(self, ctx, planned, row) -> bool:
        return True  # the planner chooses parents while allocating

    def apply(self, ctx, planned) -> list:
        rel = ctx.schema.relationship(planned.relationship)
        parent_entity, child_entity = ctx.schema.entity(rel.parent), ctx.schema.entity(rel.child)
        parent = ctx.row(planned)
        key = tuple(parent.get(k) for k in rel.parent_key)
        children = [r for r in ctx.rows[rel.child] if tuple(r.get(k) for k in rel.child_key) == key]
        ctx.rows[rel.parent] = [r for r in ctx.rows[rel.parent] if r is not parent]
        entries = [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, rel.parent, "none",
                               record_ref=record_ref(parent, parent_entity),
                               notes=f"parent row removed from output; {len(children)} {rel.child} row(s) orphaned")]
        field = rel.child_key[0]
        for child in children:
            value = format_field(child, field, child_entity.field(field))
            entries.append(LedgerEntry(planned.rule_id, self.case_class, self.defect_id, rel.child, self.check,
                                       record_ref=record_ref(child, child_entity), field=field,
                                       original_value=value, injected_value=value,
                                       notes="unchanged row whose parent was removed", row=child))
        return entries
