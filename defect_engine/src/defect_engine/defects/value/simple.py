"""NULL_VALUE, BLANK_VALUE, MISSING_FIELD, INVALID_ENUM."""
from ...fields import problem
from ..registry import register
from .base import REMOVE, SKIP, ValueDefect


@register
class NullValue(ValueDefect):
    defect_id = "NULL_VALUE"
    check = "required"

    def new_value(self, ctx, planned, f, row):
        return None if f.required else SKIP


@register
class BlankValue(ValueDefect):
    defect_id = "BLANK_VALUE"
    check = "required"

    def new_value(self, ctx, planned, f, row):
        blank = planned.params.get("value", "   ")
        return blank if f.required and not blank.strip() else SKIP


@register
class MissingField(ValueDefect):
    defect_id = "MISSING_FIELD"
    check = "required"

    def new_value(self, ctx, planned, f, row):
        return REMOVE if f.required else SKIP


@register
class InvalidEnum(ValueDefect):
    defect_id = "INVALID_ENUM"
    check = "enum"

    def new_value(self, ctx, planned, f, row):
        bad = planned.params.get("value", "UNKNOWN")
        if f.type == "array":
            items = self.current(row, planned)
            if not items or not f.items or bad in (f.items.enum or []):
                return SKIP
            index = self._rng(ctx, planned).randrange(len(items))
            return items[:index] + [bad] + items[index + 1:]
        return bad if problem(bad, f) == "enum" else SKIP
