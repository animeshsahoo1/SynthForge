"""Extra value defects (FAQ Q24: our own ids, parameters and expected checks, listed in extra_defect_catalog.json).

Each one builds a value that fails exactly its expected check and nothing earlier, using the same ``problem``
order as the validator, and skips a field where that is impossible.
"""
from ...fields import problem
from ..registry import register
from .base import SKIP, ValueDefect


def _only(check, value, f):
    return value if problem(value, f) == check else SKIP


class _Extra(ValueDefect):
    """Never a primary key column: the ledger and the validator find a row by its key."""

    def is_eligible(self, ctx, planned, row) -> bool:
        if planned.field in (ctx.schema.entity(planned.entity).primary_key or []):
            return False
        return super().is_eligible(ctx, planned, row)


@register
class EnumCaseMismatch(_Extra):
    """'SHIPPED' -> 'shipped': a near miss that only a case-sensitive enum check catches."""
    defect_id = "ENUM_CASE_MISMATCH"
    check = "enum"

    def new_value(self, ctx, planned, f, row):
        value = self.current(row, planned)
        if f.type != "category" or not isinstance(value, str) or not f.enum:
            return SKIP
        for candidate in (value.lower(), value.upper(), value.title(), value.swapcase()):
            if candidate != value and candidate not in f.enum:
                return _only("enum", candidate, f)
        return SKIP


@register
class WhitespacePadding(_Extra):
    """' AB-123 ': padding that a pattern check catches (the value looks right when printed)."""
    defect_id = "WHITESPACE_PADDING"
    check = "pattern"

    def new_value(self, ctx, planned, f, row):
        value = self.current(row, planned)
        if f.type not in ("string", "text") or not f.pattern or not isinstance(value, str):
            return SKIP
        pad = planned.params.get("pad", " ")
        for candidate in (pad + value + pad, pad + value, value + pad):
            if problem(candidate, f) == "pattern":
                return candidate
        return SKIP


@register
class TooShort(_Extra):
    """A string shorter than min_length, cut from the original so only the length check fails."""
    defect_id = "TOO_SHORT"
    check = "length"

    def new_value(self, ctx, planned, f, row):
        value = self.current(row, planned)
        if f.type not in ("string", "text") or not f.min_length or not isinstance(value, str):
            return SKIP
        for size in range(f.min_length - 1, 0, -1):
            if problem(value[:size], f) == "length":
                return value[:size]
        return SKIP


@register
class ArraySizeViolation(_Extra):
    """An array with one item past max_items (a repeat of a valid item), or one short of min_items."""
    defect_id = "ARRAY_SIZE_VIOLATION"
    check = "array_size"

    def new_value(self, ctx, planned, f, row):
        items = self.current(row, planned)
        if f.type != "array" or not isinstance(items, list):
            return SKIP
        if f.max_items is not None and items:
            longer = items + [items[i % len(items)] for i in range(f.max_items + 1 - len(items))]
            if problem(longer, f) == "array_size":
                return longer
        if f.min_items:
            return _only("array_size", items[: f.min_items - 1], f)
        return SKIP


@register
class MalformedFormat(_Extra):
    """Email without '@', UUID with a missing character, URL without its scheme: the type check catches it."""
    defect_id = "MALFORMED_FORMAT"
    check = "type"

    def new_value(self, ctx, planned, f, row):
        value = self.current(row, planned)
        if not isinstance(value, str):
            return SKIP
        if f.type == "email" and "@" in value:
            return _only("type", value.replace("@", "", 1), f)
        if f.type == "uuid" and len(value) > 1:
            return _only("type", value[:-1], f)
        if f.type == "url" and "://" in value:
            return _only("type", value.split("://", 1)[1], f)
        return SKIP
