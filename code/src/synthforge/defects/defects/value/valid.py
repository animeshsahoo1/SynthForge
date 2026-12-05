"""VALUE_OUTLIER (anomaly) and BOUNDARY_VALUE (boundary_valid): the row stays valid."""
import copy
import statistics
from decimal import Decimal

from ...adapters import rules
from ...fields import get_path, native_like, problem, quantize, value_at
from ..registry import register
from .base import SKIP, ValueDefect
from .limits import fit


def iqr_fence(values, k) -> Decimal:
    """Upper fence Q3 + k x IQR."""
    q1, _, q3 = statistics.quantiles([float(v) for v in values], n=4, method="inclusive")
    return Decimal(str(q3 + k * (q3 - q1)))


MULTIBYTE = "Zoé Ünal 東京 "  # two and three byte characters, to show that lengths count characters


def multibyte(length: int) -> str:
    text = (MULTIBYTE * (length // len(MULTIBYTE) + 1))[:length]
    return text[:-1] + "é" if text.endswith(" ") else text


def still_valid(ctx, entity, row, name, value) -> bool:
    """Would the row pass its field and rule checks with the value at `name` (a field or a dotted path such as
    vehicle.model_year), after recalculation?"""
    if "." in name:
        trial = copy.deepcopy(row)
        node, key = get_path(trial, name)
        if node is None:
            return False
        node[key] = value
        if problem(value, entity.field(name)):  # a check on an object does not look inside it
            return False
    else:
        trial = {**row, name: value}
    own = [r for r in ctx.schema.rules if r["entity"] == entity.name and r["type"] != "derived_sum"]
    for rule in own:
        rules.enforce(rule, trial, entity, ctx.schema)
    top = name.split(".")[0]
    changed = [f for f in entity.fields if f.name == top or trial.get(f.name) != row.get(f.name)]
    if any(problem(trial.get(f.name), f) for f in changed):
        return False
    return all(rules.check(r, trial, entity, ctx.schema) for r in own)


@register
class ValueOutlier(ValueDefect):
    defect_id = "VALUE_OUTLIER"
    case_class = "anomaly"
    check = "outlier"

    def new_value(self, ctx, planned, f, row):
        if f.type not in ("integer", "decimal"):
            return SKIP
        entity = ctx.schema.entity(planned.entity)
        fence = self._fence(ctx, planned)
        if fence is None:
            return SKIP
        unit = Decimal(1) if f.type == "integer" else Decimal(1).scaleb(-(f.scale if f.scale is not None else 2))
        top = Decimal(str(f.max)) if f.max is not None else fence * 2 + 10
        low = max(fence + unit, Decimal(str(planned.params.get("min", f.min if f.min is not None else fence))))
        if "min" in planned.params:
            high = min(top, Decimal(str(planned.params.get("max", top))))
        else:  # no range configured: stay in the upper part of what is allowed
            low = max(low, fence + (top - fence) / 2)
            high = top
        low, high = quantize(low, f), quantize(high, f)
        if low <= fence:
            low += int(unit) if f.type == "integer" else unit
        if low > high:
            return SKIP
        rng = self._rng(ctx, planned)
        for _ in range(10):
            steps = int((Decimal(high) - Decimal(low)) / unit)
            value = quantize(Decimal(low) + rng.randint(0, steps) * unit, f)
            if still_valid(ctx, entity, row, planned.field, value):
                return value
        return SKIP

    @staticmethod
    def _fence(ctx, planned):
        k = next((c.get("k", 3) for c in ctx.config.anomaly_checks if c.get("check") == "outlier"
                  and c.get("entity") == planned.entity and c.get("field") == planned.field), 3)
        cache = ctx.cache.setdefault("fence", {})
        key = planned.entity, planned.field, k
        if key not in cache:  # computed once, from the clean values
            values = [v for v in (value_at(r, planned.field) for r in ctx.originals[planned.entity]) if v is not None]
            cache[key] = iqr_fence(values, k) if len(values) >= 4 else None
        return cache[key]

    def notes(self, planned, f):
        return "valid value"


@register
class BoundaryValue(ValueDefect):
    defect_id = "BOUNDARY_VALUE"
    case_class = "boundary_valid"
    check = "none"

    def new_value(self, ctx, planned, f, row):
        value = self._build(ctx, planned, f, row)
        if value is SKIP or problem(value, f) or (value is None and planned.params.get("case") == "required"):
            return SKIP
        entity = ctx.schema.entity(planned.entity)
        if f.unique and (any(r is not row and value_at(r, planned.field) == value for r in ctx.originals[entity.name])
                         or (entity.name, planned.field, value) in ctx.cache.get("claimed", ())):
            return SKIP
        if not still_valid(ctx, entity, row, planned.field, value):
            return SKIP
        return native_like(self.current(row, planned), value, f.type)

    def claim(self, ctx, planned):
        """A unique field can sit on a given limit in one row only."""
        f = ctx.schema.entity(planned.entity).field(planned.field)
        if f.unique:
            value = self.new_value(ctx, planned, f, ctx.row(planned))
            ctx.cache.setdefault("claimed", set()).add((planned.entity, planned.field, value))

    def blocker(self, ctx, planned, row):
        """Why this row cannot take the boundary value, or None if no value can be built for it."""
        if "." in planned.field:
            return "boundary values on nested fields are not supported"
        entity = ctx.schema.entity(planned.entity)
        f = entity.field(planned.field)
        value = self._build(ctx, planned, f, row)
        if value is SKIP:
            return None
        failed = problem(value, f)
        if failed:
            return f"the limit value itself fails the {failed} check"
        trial = {**row, planned.field: value}
        broken = next((r["rule_id"] for r in ctx.schema.rules if r["entity"] == entity.name
                       and r["type"] != "derived_sum" and not rules.check(r, trial, entity, ctx.schema)), None)
        return f"it would break rule {broken}" if broken else "every value there is already taken"

    def _build(self, ctx, planned, f, row):
        side, current = planned.side, self.current(row, planned)
        if side in ("min", "max"):
            limit = f.min if side == "min" else f.max
            if limit is None:
                return SKIP
            return quantize(limit, f) if f.type in ("integer", "decimal") else limit
        if side in ("min_length", "max_length"):
            length = f.min_length if side == "min_length" else f.max_length
            if not length:
                return SKIP
            if planned.params.get("text") == "multibyte":
                return multibyte(length) if f.type in ("string", "text") else SKIP
            text = fit(current, length, f)
            return SKIP if text is None else text
        if side in ("min_items", "max_items"):
            length = f.min_items if side == "min_items" else f.max_items
            pool = f.items.enum if f.items else None
            if not length or not pool or length > len(pool):
                return SKIP
            return list(pool[:length])
        if side == "value":
            return planned.params.get("value", SKIP)
        if side == "rule_edge":
            rule = next((r for r in ctx.schema.rules if r["rule_id"] == planned.rule), None)
            if rule and rule["type"] == "conditional_required":
                return self._conditional(rule, planned, f, row)
            edge = rule and rules.edge(rule, row, ctx.schema.entity(planned.entity), planned.field)
            return edge or SKIP
        return SKIP

    def _conditional(self, rule, planned, f, row):
        """The two edges of "required when": present (as short as allowed) where required, empty where it is not."""
        if planned.field != rule["field"]:
            return SKIP
        required = rules.applies(rule, row)
        case = planned.params.get("case") or ("required" if required else "empty")
        if case != ("required" if required else "empty"):
            return SKIP
        if not required:
            return None
        current = self.current(row, planned)
        if f.min_length is None:
            return SKIP if current is None else current
        text = fit(current, f.min_length, f)
        return SKIP if text is None else text

    def notes(self, planned, f):
        side = planned.side
        if side == "rule_edge":
            case = {"required": ": present where required", "empty": ": empty where not required"}
            return f"{planned.rule} edge{case.get(planned.params.get('case'), '')}; must pass"
        if side == "value":
            return f"value = {planned.params.get('value')}; must pass"
        wide = " in multi-byte characters" if planned.params.get("text") == "multibyte" else ""
        return f"{side} = {getattr(f, side)}{wide}; must pass"
