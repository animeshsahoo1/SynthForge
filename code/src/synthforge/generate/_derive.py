"""Make a generated row obey the schema's rules (fallback until module 4's ``rules.enforce``).

Read from the schema's ``rules``, not hard-coded to one dataset. Handled types:

* ``derived_product``      target = operand1 x operand2 (rounded to the target's scale)
* ``derived_sum``          target = sum of a child field over this row's children
* ``conditional_required`` field kept or emptied depending on another field
* ``compare``              left <op> right: ``left`` is placed a short way after (or before) ``right``,
                           so related dates stay close together, as in real data

Other rule types (``max_duration_minutes``, ``min_age``) are not applied here.
Delete this file once ``rules.enforce`` exists and covers these types.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from graphlib import CycleError, TopologicalSorter
from math import prod
from typing import Any

from synthforge.model import Entity, Rule, Schema

MAX_DAYS_APART = 14       # a compare on dates moves left by 0 to this many days
MAX_MINUTES_APART = 120   # ... on timestamps, by up to this many minutes


def apply_rules(ctx, schema: Schema, entity: Entity, row: dict[str, Any], rng: random.Random, index: int) -> None:
    """Fix ``row`` in place so every rule of its entity holds. ``ctx`` builds child rows for sums.

    Rules that decide whether a field has a value (conditional_required, status_dependent) run first, so a
    compare or derived rule then sees the field as it will be written.
    """
    for rule in _rule_order(schema, entity.name):
        if rule.entity != entity.name:
            continue
        if rule.type == "derived_product":
            _product(entity, rule, row)
        elif rule.type == "derived_sum":
            _sum(ctx, schema, entity, rule, row, index)
        elif rule.type == "conditional_required":
            _conditional(rule, row)
        elif rule.type == "compare":
            _compare(entity, rule, row, rng)
        elif rule.type == "min_age":
            _min_age(entity, rule, row, rng)
        elif rule.type == "max_duration_minutes":
            _max_duration(entity, rule, row, rng)
        elif rule.type == "status_dependent":
            _status_dependent(entity, rule, row, rng)


def _status_dependent(entity: Entity, rule: Rule, row: dict, rng: random.Random) -> None:
    """Fill required fields, empty the ones that must be empty, keep allowed fields inside their list."""
    from .values import make_value

    from synthforge.rules import definition_problem, status_shape

    raw = rule.model_dump()
    if definition_problem(raw):  # a malformed rule is reported by the validator, not applied
        return
    field, cases = status_shape(raw)
    status = row.get(field)
    for case in cases:
        if status not in case.get("in", []):
            continue
        for name in case.get("required", []):
            if row.get(name) is None:
                row[name] = make_value(entity.field(name), rng)
        for name in case.get("empty", []):
            row[name] = None
        for name, values in case.get("allowed", {}).items():
            if row.get(name) not in values:
                row[name] = rng.choice(values)


_PRESENCE = ("conditional_required", "status_dependent")


def _rule_order(schema: Schema, entity_name: str) -> list:
    """Presence rules first; then compares so that a compare runs after any compare that moves its ``right``
    field (end >= start after start <= deadline); then the other rules in schema order. A cycle keeps schema order."""
    mine = [r for r in schema.rules if r.entity == entity_name]
    presence = [r for r in mine if r.type in _PRESENCE]
    compares = [r for r in mine if r.type == "compare"]
    rest = [r for r in mine if r.type not in _PRESENCE and r.type != "compare"]
    graph = {i: {j for j, other in enumerate(compares) if j != i and other.left == compares[i].right}
             for i in range(len(compares))}
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError:
        order = list(range(len(compares)))
    return presence + [compares[i] for i in order] + rest


def _scale_unit(entity: Entity, target: str) -> Decimal:
    scale = entity.field(target).scale
    return Decimal(10) ** -(2 if scale is None else scale)


def _product(entity: Entity, rule: Rule, row: dict) -> None:
    operands = [row[name] for name in rule.operands]
    if any(v is None for v in operands):
        return
    value = prod(Decimal(str(v)) for v in operands)
    row[rule.target] = value.quantize(_scale_unit(entity, rule.target), rounding=ROUND_HALF_UP)


def _sum(ctx, schema: Schema, entity: Entity, rule: Rule, row: dict, index: int) -> None:
    rel = schema.relationship(rule.relationship)
    key = tuple(row[c] for c in rel.parent_key)
    total = sum((child[rule.child_field] for child in ctx.child_rows(rel, index, key)), Decimal(0))
    row[rule.target] = Decimal(total).quantize(_scale_unit(entity, rule.target), rounding=ROUND_HALF_UP)


def _conditional(rule: Rule, row: dict) -> None:
    applies = row.get(rule.when["field"]) in rule.when["in"]
    if not applies and rule.otherwise == "must_be_empty":
        row[rule.field] = None
    # applies: the generated value stays (it is never empty); may_be_empty: leave as is


def _compare(entity: Entity, rule: Rule, row: dict, rng: random.Random) -> None:
    left, right = row.get(rule.left), row.get(rule.right)
    if left is None or right is None:
        return
    strict = rule.operator in (">", "<")
    sign = 1 if rule.operator in (">", ">=") else -1
    spec = entity.field(rule.left)
    if isinstance(left, datetime):
        # a timestamp compared with a date is compared by day: anchor at the start (after) or end (before) of that day
        anchor = right if isinstance(right, datetime) else datetime(
            right.year, right.month, right.day, *((0, 0, 0) if sign > 0 else (23, 59, 59)), tzinfo=timezone.utc)
        low = 1 if strict else 0
        if isinstance(right, datetime):
            step = timedelta(minutes=rng.randint(low, MAX_MINUTES_APART))
        else:
            step = timedelta(days=rng.randint(low, MAX_DAYS_APART), minutes=rng.randint(0, 1439))
        candidate = anchor + sign * step
    elif isinstance(left, date):
        candidate = right + sign * timedelta(days=rng.randint(1 if strict else 0, MAX_DAYS_APART))
    else:
        candidate = right + sign * rng.randint(1 if strict else 0, 10)
    row[rule.left] = _keep_in_range(candidate, spec.min, spec.max, rule.operator, right)


def _keep_in_range(candidate, low, high, operator: str, right):
    """Pull ``candidate`` inside the field's own min/max if the rule still holds there."""
    low, high = _as_like(low, candidate), _as_like(high, candidate)
    clamped = candidate
    if low is not None and clamped < low:
        clamped = low
    if high is not None and clamped > high:
        clamped = high
    if clamped == candidate:
        return candidate
    probe = clamped if not (isinstance(clamped, datetime) and not isinstance(right, datetime)) else clamped.date()
    holds = {">": probe > right, ">=": probe >= right, "<": probe < right, "<=": probe <= right}[operator]
    return clamped if holds else candidate


def _as_like(bound, sample):
    """A schema bound (number, ISO date or ISO timestamp text) as the same Python type as ``sample``."""
    if bound is None:
        return None
    if isinstance(sample, datetime):
        text = str(bound).replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text if "T" in text else text + "T00:00:00+00:00")
        if "T" not in str(bound):  # a bare date as a maximum means the end of that day
            parsed = parsed.replace(hour=23, minute=59, second=59)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    if isinstance(sample, date):
        return date.fromisoformat(str(bound)[:10])
    return bound


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def _min_age(entity: Entity, rule: Rule, row: dict, rng: random.Random) -> None:
    """Date of birth at least ``years`` before the reference date."""
    born, reference = row.get(rule.field), row.get(rule.reference)
    if born is None or reference is None:
        return
    cutoff = _years_before(reference.date() if isinstance(reference, datetime) else reference, rule.years)
    if born <= cutoff:
        return
    spec = entity.field(rule.field)
    earliest = date.fromisoformat(str(spec.min)[:10]) if spec.min else cutoff - timedelta(days=365 * 40)
    earliest = min(earliest, cutoff)
    row[rule.field] = earliest + timedelta(days=rng.randint(0, (cutoff - earliest).days))


def _max_duration(entity: Entity, rule: Rule, row: dict, rng: random.Random) -> None:
    """``end`` is at most ``value`` minutes after ``start``."""
    start, end = row.get(rule.start), row.get(rule.end)
    if start is None or end is None or end - start <= timedelta(minutes=rule.value):
        return
    spec = entity.field(rule.end)
    candidate = start + timedelta(minutes=rng.randint(1, rule.value))
    row[rule.end] = _keep_in_range(candidate, spec.min, spec.max, ">=", start)
