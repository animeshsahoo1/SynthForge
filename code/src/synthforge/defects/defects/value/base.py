"""Defects that change one value in one row."""
from ...fields import get_path, value_at
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_field
from ...planner.eligibility import structural
from ..base import Defect

SKIP = object()  # no suitable value can be built
REMOVE = object()  # delete the key


class ValueDefect(Defect):
    scope = "value"

    def new_value(self, ctx, planned, f, row):
        """The replacement value, REMOVE, or SKIP. Must be deterministic for (seed, rule, row)."""
        raise NotImplementedError

    def notes(self, planned, f) -> str:
        return ""

    def _rng(self, ctx, planned):
        return ctx.rng("value", planned.rule_id, planned.entity, planned.index)

    def is_eligible(self, ctx, planned, row) -> bool:
        if not structural(ctx, planned, row) or get_path(row, planned.field)[0] is None:
            return False
        f = ctx.schema.entity(planned.entity).field(planned.field)
        return self.new_value(ctx, planned, f, row) is not SKIP

    def apply(self, ctx, planned) -> list:
        row = ctx.row(planned)
        entity = ctx.schema.entity(planned.entity)
        f = entity.field(planned.field)
        new = self.new_value(ctx, planned, f, row)
        if new is SKIP:
            raise ValueError(f"{planned.rule_id}: {self.defect_id} cannot be applied to row {planned.index}")
        node, key = get_path(row, planned.field)
        ref = record_ref(row, entity)
        original = format_field(node, key, f)
        if new is REMOVE:
            node.pop(key, None)
        else:
            node[key] = new
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name,
                            self.expected_check(planned, ctx.schema), record_ref=ref, field=planned.field,
                            original_value=original, injected_value=format_field(node, key, f),
                            notes=self.notes(planned, f), row=row)]

    @staticmethod
    def current(row, planned):
        return value_at(row, planned.field)
