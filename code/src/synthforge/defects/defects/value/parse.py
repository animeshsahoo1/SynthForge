"""INVALID_TYPE and MALFORMED_DATE: values that cannot be parsed as the declared type."""
from ...fields import problem
from ..registry import register
from .base import SKIP, ValueDefect


class _Variants(ValueDefect):
    check = "type"
    defaults: dict = {}

    def new_value(self, ctx, planned, f, row):
        configured = planned.params.get("variants")
        if not isinstance(configured, dict):
            configured = ctx.catalog[self.defect_id].parameters.get("variants", {})
        variants = configured.get(f.type) or self.defaults.get(f.type)
        if not variants:
            return SKIP
        value = variants[planned.sequence % len(variants)]
        if "<local>" in value or "<domain>" in value:
            local, _, domain = str(self.current(row, planned)).partition("@")
            value = value.replace("<local>", local).replace("<domain>", domain)
        elif f.unique or ctx.schema.entity(planned.entity).primary_key == [planned.field]:
            # a unique or key field must not get the same bad value in two rows (it would also fail uniqueness)
            value = f"{value}-{planned.index + 1}"
        return value if problem(value, f) == "type" else SKIP


@register
class InvalidType(_Variants):
    defect_id = "INVALID_TYPE"
    defaults = {"date": ["not-a-date"], "timestamp": ["not-a-timestamp"]}


@register
class MalformedDate(_Variants):
    defect_id = "MALFORMED_DATE"
