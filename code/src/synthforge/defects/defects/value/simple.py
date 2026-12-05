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


def near_miss(value, allowed, style: str):
    """An allowed value mistyped the way a person would: other letter case, or stray spaces. None if there is none."""
    if not isinstance(value, str):
        return None
    if style == "wrong_case":
        tries = (value.title(), value.lower(), value.capitalize())
    elif style == "padded":
        tries = (f" {value} ",)
    else:
        raise ValueError(f"unknown INVALID_ENUM style {style!r}")
    return next((t for t in tries if t not in allowed), None)


@register
class InvalidEnum(ValueDefect):
    defect_id = "INVALID_ENUM"
    check = "enum"

    def new_value(self, ctx, planned, f, row):
        bad, style = planned.params.get("value", "UNKNOWN"), planned.params.get("style")
        if f.type == "array":
            items = self.current(row, planned)
            if not items or not f.items:
                return SKIP
            index = self._rng(ctx, planned).randrange(len(items))
            if style:
                bad = near_miss(items[index], f.items.enum or [], style)
            if bad is None or bad in (f.items.enum or []):
                return SKIP
            return items[:index] + [bad] + items[index + 1:]
        if style:
            bad = near_miss(self.current(row, planned), f.enum or [], style)
        return bad if bad is not None and problem(bad, f) == "enum" else SKIP
