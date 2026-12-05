"""OUT_OF_RANGE, EXCESSIVE_LENGTH, ILLEGAL_CHARACTERS."""
import re
from datetime import timedelta
from decimal import Decimal

from ...fields import format_temporal, parse_temporal, problem, quantize, step
from ..registry import register
from .base import SKIP, ValueDefect

FILLER = "Sample text."


def stretch(base: str, length: int, pattern: str | None) -> str | None:
    """A string of exactly `length` characters built from `base` that still matches the pattern."""
    letters = "".join(c for c in base if c.isalnum()) or "x"
    for seed, joiner in ((base, " "), (letters, ""), ("x", "")):
        text = joiner.join([seed] * (length // len(seed) + 2))[:length]
        if text.endswith(" "):
            text = text[:-1] + "x"
        if not pattern or re.search(pattern, text):
            return text
    return None


def fit(current, length: int, f) -> str | None:
    """A value of exactly `length` characters that keeps the shape of the field's type, or None."""
    if f.type == "email":
        base = current if isinstance(current, str) and "@" in current else "user@example.test"
        local, _, domain = base.partition("@")
        room = length - len(domain) - 1
        if room < 1:
            return None
        local = (local + "x" * room)[:room]
        return (local[:-1] + "x" if local.endswith(".") else local) + "@" + domain
    if f.type == "url":
        base = current if isinstance(current, str) and current.startswith("http") else "https://example.com"
        if len(base) >= length:
            return base if len(base) == length else None
        return base.rstrip("/") + "/" + "a" * (length - len(base.rstrip("/")) - 1)
    return stretch(current if isinstance(current, str) and current.strip() else FILLER, length, f.pattern)


@register
class OutOfRange(ValueDefect):
    defect_id = "OUT_OF_RANGE"
    check = "range"

    def expected_check(self, planned, schema):
        return "array_size" if schema.entity(planned.entity).field(planned.field).type == "array" else "range"

    def new_value(self, ctx, planned, f, row):
        rng = self._rng(ctx, planned)
        far = planned.params.get("mode", "far") != "just_outside"
        wanted = planned.params.get("side")
        sides = [wanted] if wanted in ("above", "below") else ["above", "below"]
        if len(sides) == 2:
            rng.shuffle(sides)
        for side in sides:
            if f.type == "array":
                value = self._array(ctx, f, self.current(row, planned), side, far)
            else:
                value = self._scalar(f, side, far, rng, self._apart(ctx, planned, f))
            if value is not SKIP and problem(value, f) in ("range", "array_size"):
                return value
        return SKIP

    @staticmethod
    def _apart(ctx, planned, f) -> int:
        """Extra distance that keeps rows apart. A unique or key field must not get the same bad value twice
        (two rows breaking the range would also break uniqueness, a second cause for one ledger row)."""
        entity = ctx.schema.entity(planned.entity)
        unique = f.unique or entity.primary_key == [planned.field]
        return planned.index + 1 if unique and planned.index is not None else 0

    def _scalar(self, f, side, far, rng, apart=0):
        limit = f.max if side == "above" else f.min
        if limit is None:
            return SKIP
        sign = 1 if side == "above" else -1
        if f.type in ("date", "timestamp"):
            delta = timedelta(days=rng.randint(200, 500)) if far else step(f.type)
            return format_temporal(parse_temporal(limit, f.type) + sign * (delta + apart * step(f.type)), f.type)
        limit = Decimal(str(limit))
        if far:
            span = Decimal(str(f.max)) - Decimal(str(f.min)) if None not in (f.min, f.max) else abs(limit)
            delta = max(span / 4, Decimal(10)) * Decimal(rng.randint(100, 120)) / 100
        else:
            delta = Decimal(1) if f.type == "integer" else Decimal(1).scaleb(-(f.scale if f.scale is not None else 2))
        unit = Decimal(1) if f.type == "integer" else Decimal(1).scaleb(-(f.scale if f.scale is not None else 2))
        return quantize(limit + sign * (delta + apart * unit), f)

    def _array(self, ctx, f, items, side, far):
        items = list(items or [])
        if side == "above":
            if f.max_items is None:
                return SKIP
            pool = (f.items.enum if f.items else None) or items or ["item"]
            ordered = [v for v in pool if v not in items] + list(pool)
            wanted = f.max_items + (3 if far else 1)
            while len(items) < wanted:
                items.append(ordered[len(items) % len(ordered)])
            return items
        if not f.min_items:
            return SKIP
        if f.min_items == 1 and {"csv", "xlsx"} & set(ctx.config.formats):
            return SKIP  # an empty list is an empty cell there, which reads as "required"
        return items[: f.min_items - 1]


@register
class ExcessiveLength(ValueDefect):
    defect_id = "EXCESSIVE_LENGTH"
    check = "length"

    def new_value(self, ctx, planned, f, row):
        if f.max_length is None or f.enum:
            return SKIP
        base = self.current(row, planned)
        extra = int(planned.params.get("extra", 15))
        if extra < 1:
            return SKIP
        text = stretch(base if isinstance(base, str) and base.strip() else FILLER, f.max_length + extra, f.pattern)
        return SKIP if text is None else text


@register
class IllegalCharacters(ValueDefect):
    defect_id = "ILLEGAL_CHARACTERS"
    check = "pattern"

    def new_value(self, ctx, planned, f, row):
        value, chars = self.current(row, planned), planned.params.get("chars", "<>")
        if not isinstance(value, str) or not f.pattern or len(value) < len(chars):
            return SKIP
        start = (len(value) - len(chars)) // 2
        text = value[:start] + chars + value[start + len(chars):]
        return text if problem(text, f) == "pattern" else SKIP
