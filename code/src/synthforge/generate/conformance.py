"""Independent self-check of generated rows against the schema.

Written separately from the generator on purpose: it re-reads the schema and tests every
value, key and rule from scratch, so a mistake in the generator cannot hide in the checker.
Used by the tests (and available to CI). Returns a list of ``where: reason`` problems; an
empty list means the data is exactly what the schema says.
"""

from __future__ import annotations

import re
import uuid
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from synthforge.model import Config, FieldSpec, Schema

META_KEYS = {"_row_id", "_position"}
_SAFE_DOMAINS = ("example.test", "example.com", "example.org", "example.net")


def check_rows(schema: Schema, data: dict[str, list[dict]], config: Optional[Config] = None,
               counts: Optional[dict[str, int]] = None) -> list[str]:
    """Every problem found in ``data`` (entity name -> rows). Empty list: all correct."""
    problems: list[str] = []
    for entity in schema.entities:
        rows = data.get(entity.name, [])
        if counts is not None and counts.get(entity.name) != len(rows):
            problems.append(f"{entity.name}: expected {counts.get(entity.name)} rows, got {len(rows)}")
        _check_entity(entity, rows, problems)
    _check_relationships(schema, data, problems)
    _check_rules(schema, data, problems)
    if config is not None and config.date_range is not None:
        _check_date_range(config, data, problems)
    return problems


# ---- rows and fields ----------------------------------------------------------------------------

def _check_entity(entity, rows: list[dict], problems: list[str]) -> None:
    names = [f.name for f in entity.fields]
    expected_keys = set(names) | META_KEYS
    for position, row in enumerate(rows, start=1):
        where = f"{entity.name}[{position}]"
        if set(row) != expected_keys:
            problems.append(f"{where}: keys differ from the schema (extra {sorted(set(row) - expected_keys)}, "
                            f"missing {sorted(expected_keys - set(row))})")
            continue
        if row["_position"] != position or row["_row_id"] != f"{entity.name}:{position}":
            problems.append(f"{where}: _position/_row_id are {row['_position']}/{row['_row_id']}")
        for f in entity.fields:
            _check_value(f"{where}.{f.name}", f, row[f.name], problems,
                         required=f.required or f.name in entity.primary_key)
    # uniqueness: unique fields, single primary key, composite primary key
    for f in entity.fields:
        if f.unique or entity.primary_key == [f.name]:
            _no_repeats(entity.name, [f.name], rows, problems)
    if len(entity.primary_key) > 1:
        _no_repeats(entity.name, entity.primary_key, rows, problems)


def _no_repeats(entity: str, columns: list[str], rows: list[dict], problems: list[str]) -> None:
    seen = Counter(tuple(r[c] for c in columns) for r in rows if all(r[c] is not None for c in columns))
    repeated = [key for key, n in seen.items() if n > 1]
    if repeated:
        problems.append(f"{entity}.{'+'.join(columns)}: {len(repeated)} repeated value(s), e.g. {repeated[0]}")


def _check_value(where: str, f: FieldSpec, value: Any, problems: list[str], required: bool) -> None:
    if value is None:
        if required:
            problems.append(f"{where}: required but empty")
        return
    before = len(problems)
    _check_type(where, f, value, problems)
    if len(problems) > before:
        return  # wrong type: the other checks would only repeat the same mistake
    if f.type == "array":
        _check_array(where, f, value, problems)
        return
    if f.type == "object":
        _check_object(where, f, value, problems)
        return
    if f.enum is not None and value not in f.enum:
        problems.append(f"{where}: {value!r} is not in {f.enum}")
    if f.pattern and isinstance(value, str) and not re.fullmatch(f.pattern, value):
        problems.append(f"{where}: {value!r} does not match {f.pattern}")
    if isinstance(value, str):
        if f.min_length is not None and len(value) < f.min_length:
            problems.append(f"{where}: length {len(value)} is under {f.min_length}")
        if f.max_length is not None and len(value) > f.max_length:
            problems.append(f"{where}: length {len(value)} is over {f.max_length}")
    if f.type in ("integer", "decimal"):
        low = None if f.min is None else Decimal(str(f.min))
        high = None if f.max is None else Decimal(str(f.max))
        if low is not None and Decimal(value) < low:
            problems.append(f"{where}: {value} is under the minimum {f.min}")
        if high is not None and Decimal(value) > high:
            problems.append(f"{where}: {value} is over the maximum {f.max}")
    if f.type in ("date", "timestamp"):
        _check_time_bounds(where, f, value, problems)


def _check_array(where: str, f, value: list, problems: list[str]) -> None:
    if f.min_items is not None and len(value) < f.min_items:
        problems.append(f"{where}: {len(value)} items is under {f.min_items}")
    if f.max_items is not None and len(value) > f.max_items:
        problems.append(f"{where}: {len(value)} items is over {f.max_items}")
    if f.unique_items and len({repr(v) for v in value}) != len(value):
        problems.append(f"{where}: has a repeated item but items must be unique")
    for i, item in enumerate(value):
        _check_value(f"{where}[{i}]", f.items, item, problems, required=True)


def _check_object(where: str, f, value: dict, problems: list[str]) -> None:
    names = {sub.name for sub in f.fields}
    if set(value) != names:
        problems.append(f"{where}: keys differ from the schema (extra {sorted(set(value) - names)}, "
                        f"missing {sorted(names - set(value))})")
        return
    for sub in f.fields:
        _check_value(f"{where}.{sub.name}", sub, value[sub.name], problems, required=sub.required)


def _check_type(where: str, f: FieldSpec, value: Any, problems: list[str]) -> None:
    kind = f.type
    ok = {
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "decimal": isinstance(value, Decimal),
        "boolean": isinstance(value, bool),
        "string": isinstance(value, str), "text": isinstance(value, str),
        "category": isinstance(value, (str, int)) and not isinstance(value, bool),
        "date": isinstance(value, date) and not isinstance(value, datetime),
        "timestamp": isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset().total_seconds() == 0,
        "uuid": isinstance(value, str) and _is_uuid4(value),
        "email": isinstance(value, str) and re.fullmatch(r"[^@\s]+@[^@\s]+", value) is not None
                 and value.rsplit("@", 1)[1] in _SAFE_DOMAINS,
        "url": isinstance(value, str) and re.fullmatch(r"https?://[^/\s]+(/\S*)?", value) is not None
               and _safe_host(value),
        "array": isinstance(value, list), "object": isinstance(value, dict),
    }[kind]
    if not ok:
        problems.append(f"{where}: {value!r} is not a valid {kind}")
    elif kind == "decimal":
        scale = 2 if f.scale is None else f.scale
        if value.as_tuple().exponent != -scale:
            problems.append(f"{where}: {value} does not have exactly {scale} decimal places")


def _is_uuid4(text: str) -> bool:
    try:
        return str(uuid.UUID(text)) == text and uuid.UUID(text).version == 4
    except ValueError:
        return False


def _safe_host(url: str) -> bool:
    host = url.split("//", 1)[1].split("/", 1)[0]
    return host.endswith(_SAFE_DOMAINS)


def _check_time_bounds(where: str, f: FieldSpec, value, problems: list[str]) -> None:
    day = value.date() if isinstance(value, datetime) else value
    if f.min is not None and day.isoformat() < str(f.min)[:10]:
        problems.append(f"{where}: {value} is before the minimum {f.min}")
    if f.max is not None and day.isoformat() > str(f.max)[:10]:
        problems.append(f"{where}: {value} is after the maximum {f.max}")


# ---- relationships ------------------------------------------------------------------------------

def _check_relationships(schema: Schema, data: dict[str, list[dict]], problems: list[str]) -> None:
    for rel in schema.relationships:
        parents = {tuple(r[c] for c in rel.parent_key) for r in data.get(rel.parent, [])}
        children = data.get(rel.child, [])
        used: Counter = Counter()
        for position, row in enumerate(children, start=1):
            key = tuple(row[c] for c in rel.child_key)
            where = f"{rel.child}[{position}].{'+'.join(rel.child_key)}"
            if all(v is None for v in key):
                if not rel.optional_parent:
                    problems.append(f"{where}: empty, but {rel.relationship_id} needs a parent")
            elif key not in parents:
                problems.append(f"{where}: {key} has no parent in {rel.parent} ({rel.relationship_id})")
            else:
                used[key] += 1
        if rel.cardinality == "one_to_one" and any(n > 1 for n in used.values()):
            problems.append(f"{rel.child}: a {rel.parent} has more than one child ({rel.relationship_id} is one-to-one)")


# ---- rules (re-implemented here, not borrowed from the generator) ---------------------------------

def _check_rules(schema: Schema, data: dict[str, list[dict]], problems: list[str]) -> None:
    for rule in schema.rules:
        extra = rule.model_extra or {}
        for position, row in enumerate(data.get(rule.entity, []), start=1):
            where = f"{rule.entity}[{position}] {rule.rule_id}"
            try:
                _check_row_rule(schema, rule, extra, row, where, problems)
            except (TypeError, ValueError, KeyError, ArithmeticError) as exc:
                problems.append(f"{where}: skipped, a field it needs holds a wrong-typed or missing value")
        if rule.type == "derived_sum":
            try:
                _check_sum(schema, data, rule, extra, problems)
            except (TypeError, ValueError, KeyError, ArithmeticError) as exc:
                problems.append(f"{rule.entity} {rule.rule_id}: skipped, a field it needs holds a wrong-typed or missing value")


def _by_day(a, b):
    """A timestamp compared with a plain date is compared by its day (as the sample rules say)."""
    if isinstance(a, datetime) and isinstance(b, date) and not isinstance(b, datetime):
        return a.date(), b
    if isinstance(b, datetime) and isinstance(a, date) and not isinstance(a, datetime):
        return a, b.date()
    return a, b


_COMPARE = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b, "<=": lambda a, b: a <= b}


def _check_row_rule(schema: Schema, rule, extra: dict, row: dict, where: str, problems: list[str]) -> None:
    if rule.type == "derived_product":
        a, b = (row[n] for n in extra["operands"])
        unit = Decimal(10) ** -_scale(schema, rule.entity, extra["target"])
        if None not in (a, b) and row[extra["target"]] != (Decimal(str(a)) * Decimal(str(b))).quantize(unit, rounding="ROUND_HALF_UP"):
            problems.append(f"{where}: {extra['target']} is not {extra['operands'][0]} x {extra['operands'][1]}")
    elif rule.type == "conditional_required":
        applies = row[extra["when"]["field"]] in extra["when"]["in"]
        empty = row[extra["field"]] is None
        if applies and empty:
            problems.append(f"{where}: {extra['field']} is required here but empty")
        if not applies and extra.get("otherwise") == "must_be_empty" and not empty:
            problems.append(f"{where}: {extra['field']} must be empty here")
    elif rule.type == "status_dependent":
        if "cases" in extra:
            field, cases = extra["field"], extra["cases"]
        else:  # short form: field must equal value when when.field is in when.in
            field = extra["when"]["field"]
            cases = [{"in": extra["when"]["in"], "allowed": {extra["field"]: [extra["value"]]}}]
        status = row[field]
        for case in cases:
            if status not in case.get("in", []):
                continue
            for name in case.get("required", []):
                if row.get(name) is None:
                    problems.append(f"{where}: {name} is required when {field} is {status}")
            for name in case.get("empty", []):
                if row.get(name) is not None:
                    problems.append(f"{where}: {name} must be empty when {field} is {status}")
            for name, values in case.get("allowed", {}).items():
                if row.get(name) is not None and row.get(name) not in values:
                    problems.append(f"{where}: {name} {row.get(name)!r} is not allowed when {field} is {status}")
    elif rule.type == "min_age":
        born, reference = row[extra["field"]], row[extra["reference"]]
        if born is not None and reference is not None:
            ref_day = reference.date() if isinstance(reference, datetime) else reference
            try:
                cutoff = ref_day.replace(year=ref_day.year - extra["years"])
            except ValueError:
                cutoff = ref_day.replace(year=ref_day.year - extra["years"], day=28)
            if born > cutoff:
                problems.append(f"{where}: {extra['field']} {born} is under {extra['years']} years before {reference}")
    elif rule.type == "max_duration_minutes":
        start, end = row[extra["start"]], row[extra["end"]]
        if start is not None and end is not None and (end - start).total_seconds() > extra["value"] * 60:
            problems.append(f"{where}: {extra['end']} is more than {extra['value']} minutes after {extra['start']}")
    elif rule.type == "compare":
        left, right = _by_day(row[extra["left"]], row[extra["right"]])
        if left is not None and right is not None and not _COMPARE[extra["operator"]](left, right):
            problems.append(f"{where}: {extra['left']} {extra['operator']} {extra['right']} is false")


def _scale(schema: Schema, entity: str, field: str) -> int:
    scale = schema.entity(entity).field(field).scale
    return 2 if scale is None else scale


def _check_sum(schema: Schema, data: dict, rule, extra: dict, problems: list[str]) -> None:
    rel = schema.relationship(extra["relationship"])
    totals: dict[tuple, Decimal] = {}
    for child in data.get(rel.child, []):
        key = tuple(child[c] for c in rel.child_key)
        totals[key] = totals.get(key, Decimal(0)) + child[extra["child_field"]]
    for position, row in enumerate(data.get(rule.entity, []), start=1):
        expected = totals.get(tuple(row[c] for c in rel.parent_key), Decimal(0))
        if row[extra["target"]] != expected:
            problems.append(f"{rule.entity}[{position}] {rule.rule_id}: {extra['target']} is {row[extra['target']]}, "
                            f"the sum of its {rel.child} is {expected}")


def _check_date_range(config: Config, data: dict, problems: list[str]) -> None:
    entity, field = config.date_range.field.split(".", 1)
    for position, row in enumerate(data.get(entity, []), start=1):
        value = row.get(field)
        day = value.date() if isinstance(value, datetime) else value
        if isinstance(day, date) and not (config.date_range.start[:10] <= day.isoformat() <= config.date_range.end[:10]):
            problems.append(f"{entity}[{position}].{field}: {value} is outside the config's date_range")
