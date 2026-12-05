"""ARRAY_DUPLICATE_ITEMS, UNKNOWN_FIELD and RESPONSE_CONTRACT_BREAK: changes to the body of a request or response."""
from ...fields import problem
from ...ledger import LedgerEntry, record_ref
from ...ledger.format import format_field
from ..base import Defect
from ..registry import register
from ..value.base import SKIP, ValueDefect


@register
class ArrayDuplicateItems(ValueDefect):
    """A value repeated in an array that must hold each value once (``unique_items``)."""
    defect_id = "ARRAY_DUPLICATE_ITEMS"
    check = "array_unique"

    def new_value(self, ctx, planned, f, row):
        items = self.current(row, planned)
        if f.type != "array" or not f.unique_items or not items:
            return SKIP
        rng = self._rng(ctx, planned)
        if len(items) == 1:
            return items + items if f.max_items is None or f.max_items >= 2 else SKIP
        i, j = rng.sample(range(len(items)), 2)
        out = list(items)
        if f.max_items is None or len(items) < f.max_items:
            return out + [items[i]]
        out[j] = items[i]  # at the size limit: copy over another item, so only uniqueness fails
        return out


@register
class UnknownField(Defect):
    """A key the contract does not have is added to the body."""
    defect_id = "UNKNOWN_FIELD"
    scope = "record"
    check = "unknown_field"

    def _name(self, planned):
        return str(planned.params.get("name") or "unexpected_field")

    def is_eligible(self, ctx, planned, row) -> bool:
        entity = ctx.schema.entity(planned.entity)
        return self._name(planned) not in row and self._name(planned) not in {f.name for f in entity.fields}

    def apply(self, ctx, planned) -> list:
        row, entity = ctx.row(planned), ctx.schema.entity(planned.entity)
        name, value = self._name(planned), planned.params.get("value", "unexpected")
        row[name] = value
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name, self.check,
                            record_ref=record_ref(row, entity), field=name, original_value="", injected_value=str(value),
                            notes="field that is not in the contract", row=row)]


@register
class ResponseContractBreak(Defect):
    """A response body that does not follow its contract: a required field is missing, or has the wrong type."""
    defect_id = "RESPONSE_CONTRACT_BREAK"
    scope = "value"
    VARIANTS = ("missing_required", "wrong_type")
    WRONG = {"integer": "not-a-number", "decimal": "not-a-number", "boolean": "maybe", "string": 12345, "text": 12345,
             "category": 12345, "date": 20261231, "timestamp": 20261231, "uuid": 12345, "email": 12345, "url": 12345}

    def _variant(self, planned) -> str:
        return str(planned.params.get("variant") or "missing_required")

    def _field(self, ctx, planned, row):
        """The top-level field to break, chosen the same way every run; None if no field can take this variant."""
        entity = ctx.schema.entity(planned.entity)
        variant = self._variant(planned)
        if variant not in self.VARIANTS:
            return None
        fixed = set(entity.primary_key)
        options = [f for f in entity.fields if f.name in row and row[f.name] is not None
                   and (variant == "wrong_type" and f.type in self.WRONG and problem(self.WRONG[f.type], f) == "type"
                        or variant == "missing_required" and f.required and f.name not in fixed)]
        if not options:
            return None
        return options[ctx.rng("contract", planned.rule_id, planned.index).randrange(len(options))]

    def is_eligible(self, ctx, planned, row) -> bool:
        return self._field(ctx, planned, row) is not None

    def expected_check(self, planned, schema) -> str:
        return "type" if self._variant(planned) == "wrong_type" else "required"

    def apply(self, ctx, planned) -> list:
        row, entity = ctx.row(planned), ctx.schema.entity(planned.entity)
        f = self._field(ctx, planned, row)
        original, ref = format_field(row, f.name, f), record_ref(row, entity)
        if self._variant(planned) == "wrong_type":
            row[f.name] = self.WRONG[f.type]
        else:
            row.pop(f.name)
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name,
                            self.expected_check(planned, ctx.schema), record_ref=ref, field=f.name,
                            original_value=original, injected_value="" if f.name not in row else str(row[f.name]),
                            notes=f"response breaks its contract ({self._variant(planned)})", row=row)]
