"""DUPLICATE_RECORD and DUPLICATE_KEY: a row is added at the end of the entity."""
import copy
from decimal import Decimal

from ...fields import problem
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_field
from ...planner.eligibility import derived_targets
from ..base import Defect
from ..registry import register


class RecordDefect(Defect):
    scope = "record"

    def copy_of(self, ctx, planned, row):
        """(new row, ledger note), or None if no suitable copy exists."""
        raise NotImplementedError

    def is_eligible(self, ctx, planned, row) -> bool:
        return self.copy_of(ctx, planned, row) is not None

    def apply(self, ctx, planned) -> list:
        entity = ctx.schema.entity(planned.entity)
        built = self.copy_of(ctx, planned, ctx.row(planned))
        if built is None:
            raise ValueError(f"{planned.rule_id}: {self.defect_id} cannot be applied to row {planned.index}")
        row, note = built
        ctx.rows[entity.name].append(row)
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name, self.check,
                            record_ref=record_ref(row, entity), notes=note, row=row)]


@register
class DuplicateRecord(RecordDefect):
    defect_id = "DUPLICATE_RECORD"
    check = "duplicate_record"

    def copy_of(self, ctx, planned, row):
        return copy.deepcopy(row), "exact copy appended at end of entity"


@register
class DuplicateKey(RecordDefect):
    defect_id = "DUPLICATE_KEY"
    check = "primary_key_unique"
    PREFERENCE = ("integer", "decimal", "boolean", "category")

    def copy_of(self, ctx, planned, row):
        """Same primary key, one other field changed to a different valid value."""
        entity = ctx.schema.entity(planned.entity)
        if not entity.primary_key:
            return None
        fixed = set(entity.primary_key) | derived_targets(ctx.schema, entity.name)
        for r in ctx.schema.relationships:
            fixed.update(r.child_key if r.child == entity.name else [])
            fixed.update(r.parent_key if r.parent == entity.name else [])
        fields = [f for f in entity.fields if f.name not in fixed and not f.unique and f.type in self.PREFERENCE
                  and row.get(f.name) is not None]
        for f in sorted(fields, key=lambda f: self.PREFERENCE.index(f.type)):
            for value in self._others(f, row[f.name]):
                if value != row[f.name] and problem(value, f) is None:
                    changed = {**copy.deepcopy(row), f.name: value}
                    note = (f"copy with same key and {f.name} changed from {format_field(row, f.name, f)} "
                            f"to {format_field(changed, f.name, f)}, appended at end")
                    return changed, note
        return None

    @staticmethod
    def _others(f, value):
        if f.type == "boolean":
            return [not value]
        if f.type == "category":
            return f.enum or []
        unit = 1 if f.type == "integer" else Decimal(1)
        return [value + unit, value - unit]
