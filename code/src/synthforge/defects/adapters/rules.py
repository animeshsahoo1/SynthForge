# STAND-IN: replaced at merge by person 4 (synthforge.rules: check, violate, enforce)
"""Schema rules: is it satisfied, restore it, break it, or put a row exactly on its edge."""
import operator
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from ..fields import format_temporal, native_like, parse_temporal, problem, step, value_at

OPERATORS = {">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt, "==": operator.eq}


def _status_cases(rule, row):
    from synthforge.rules import status_shape

    field, cases = status_shape(rule)
    status = value_at(row, field)
    return [case for case in cases if status in case.get("in", [])]


def _shape(rule):
    from synthforge.rules import status_shape

    return status_shape(rule)


def _status_broken(rule, row) -> bool:
    for case in _status_cases(rule, row):
        if any(value_at(row, n) is None for n in case.get("required", [])):
            return True
        if any(value_at(row, n) is not None for n in case.get("empty", [])):
            return True
        if any(value_at(row, n) is not None and value_at(row, n) not in values
               for n, values in case.get("allowed", {}).items()):
            return True
    return False


def _status_optional(rule) -> set:
    """Fields of a status_dependent rule that may be empty in a valid row."""
    names = set()
    for case in _shape(rule)[1]:
        names |= set(case.get("required", [])) | set(case.get("empty", [])) | set(case.get("allowed", {}))
    return names


def involved(rule: dict) -> list:
    kind = rule["type"]
    if kind == "status_dependent":
        field, cases = _shape(rule)
        names = [field]
        for case in cases:
            names += [*case.get("required", []), *case.get("empty", []), *case.get("allowed", {})]
        return list(dict.fromkeys(names))
    if kind == "compare":
        return [rule["left"], rule["right"]]
    if kind == "derived_product":
        return [rule["target"], *rule["operands"]]
    if kind == "derived_sum":
        return [rule["target"]]
    if kind == "conditional_required":
        return [rule["field"], rule["when"]["field"]]
    if kind == "min_age":
        return [rule["field"], rule["reference"]]
    if kind == "max_duration_minutes":
        return [rule["start"], rule["end"]]
    raise ValueError(f"unknown rule type {kind!r}")


def _quantize(value, f):
    return value.quantize(Decimal(1).scaleb(-(f.scale or 0)), rounding=ROUND_HALF_UP)


def _expected(rule, row, entity, schema, children):
    """Value a derived target should have."""
    target = entity.field(rule["target"])
    if rule["type"] == "derived_product":
        total = Decimal(1)
        for name in rule["operands"]:
            total *= Decimal(str(value_at(row, name)))
    else:
        total = sum((Decimal(str(c[rule["child_field"]])) for c in children), Decimal(0))
    return _quantize(total, target)


def _pair(rule, row, entity):
    """Compare operands as comparable values; a timestamp against a date is compared by date."""
    values, types = [], []
    for name in (rule["left"], rule["right"]):
        f = entity.field(name)
        raw = value_at(row, name)
        types.append(f.type)
        values.append(parse_temporal(raw, f.type) if f.type in ("date", "timestamp") else raw)
    if types == ["timestamp", "date"]:
        values[0] = values[0] and values[0].date()
    if types == ["date", "timestamp"]:
        values[1] = values[1] and values[1].date()
    return values


def _age_limit(reference, years):
    try:
        return reference.replace(year=reference.year - years)
    except ValueError:  # 29 February
        return reference.replace(year=reference.year - years, day=28)


def evaluable(rule, row, entity, schema, children) -> bool:
    """A rule is evaluated only when every field it uses is valid."""
    for name in involved(rule):
        if rule["type"] == "conditional_required" and name == rule["field"] and value_at(row, name) is None:
            continue
        if rule["type"] == "status_dependent" and name in _status_optional(rule) and value_at(row, name) is None:
            continue
        if problem(value_at(row, name), entity.field(name)):
            return False
    if rule["type"] == "derived_sum":
        child = schema.entity(schema.relationship(rule["relationship"]).child)
        return not any(problem(c.get(rule["child_field"]), child.field(rule["child_field"])) for c in children)
    return True


def check(rule, row, entity, schema, children=()) -> bool:
    """True if satisfied or not applicable."""
    if not evaluable(rule, row, entity, schema, children):
        return True
    kind = rule["type"]
    if kind == "compare":
        left, right = _pair(rule, row, entity)
        return left is None or right is None or OPERATORS[rule["operator"]](left, right)
    if kind in ("derived_product", "derived_sum"):
        return Decimal(str(value_at(row, rule["target"]))) == _expected(rule, row, entity, schema, children)
    if kind == "status_dependent":
        return not _status_broken(rule, row)
    if kind == "conditional_required":
        present = value_at(row, rule["field"]) is not None
        if value_at(row, rule["when"]["field"]) in rule["when"]["in"]:
            return present
        return not (present and rule.get("otherwise") == "must_be_empty")
    if kind == "min_age":
        born = parse_temporal(value_at(row, rule["field"]), "date")
        reference = parse_temporal(value_at(row, rule["reference"]), "date")
        return born is None or reference is None or born <= _age_limit(reference, rule["years"])
    start = parse_temporal(value_at(row, rule["start"]), "timestamp")
    end = parse_temporal(value_at(row, rule["end"]), "timestamp")
    return start is None or end is None or end - start <= timedelta(minutes=rule["value"])


def enforce(rule, row, entity, schema, children=()) -> bool:
    """Recalculate a derived target. Returns True if the value changed."""
    if rule["type"] not in ("derived_product", "derived_sum") or not evaluable(rule, row, entity, schema, children):
        return False
    wanted = _expected(rule, row, entity, schema, children)
    changed = Decimal(str(row[rule["target"]])) != wanted
    if changed:
        row[rule["target"]] = wanted
    return changed


def _candidates(rule, row, entity, schema, rng, children, just_outside=False):
    """Possible (field, new value) changes that would break the rule."""
    kind = rule["type"]
    if kind in ("derived_product", "derived_sum"):
        f = entity.field(rule["target"])
        delta = Decimal(1).scaleb(-(f.scale or 0)) if kind == "derived_product" else Decimal(1)
        value = Decimal(str(row[rule["target"]]))
        for new in (value + delta, value - delta):
            yield rule["target"], _quantize(new, f)
    elif kind == "status_dependent":
        cases = _status_cases(rule, row)
        for case in cases:  # a required value removed
            for name in case.get("required", []):
                if value_at(row, name) is not None:
                    yield name, None
        for case in cases:  # a value outside the allowed list, still inside the field's own enum
            for name, values in case.get("allowed", {}).items():
                for other in entity.field(name).enum or []:
                    if other not in values:
                        yield name, other
                        break
        status, cases = _shape(rule)
        for case in cases:  # a status whose case this row breaks
            for value in case["in"]:
                if value != value_at(row, status) and _status_broken(rule, {**row, status: value}):
                    yield status, value
    elif kind == "conditional_required":
        name, when = rule["field"], value_at(row, rule["when"]["field"])
        if when in rule["when"]["in"] and value_at(row, name) is not None:
            yield name, None
    elif kind == "min_age":
        reference = parse_temporal(value_at(row, rule["reference"]), "date")
        if reference:
            yield rule["field"], (_age_limit(reference, rule["years"]) + timedelta(days=1)).isoformat()
    elif kind == "max_duration_minutes":
        start = parse_temporal(value_at(row, rule["start"]), "timestamp")
        if start:
            over = 1 if just_outside else 60
            yield rule["end"], format_temporal(start + timedelta(minutes=rule["value"] + over), "timestamp")
    else:
        op, (left, right) = rule["operator"], _pair(rule, row, entity)
        if left is None or right is None:
            return
        for name, other, sign in ((rule["left"], right, 1), (rule["right"], left, -1)):
            f = entity.field(name)
            if f.type not in ("date", "timestamp"):
                continue
            current = parse_temporal(value_at(row, name), f.type)
            direction = sign * (-1 if op in (">=", ">") else 1)  # which way the field must move
            base = parse_temporal(value_at(row, rule["right" if sign == 1 else "left"]),
                                  entity.field(rule["right" if sign == 1 else "left"]).type)
            if type(base) is not type(current):  # date against timestamp
                base = current.replace(year=base.year, month=base.month, day=base.day)
            by_day = f.type == "date" or _by_date(rule, entity)
            if just_outside:
                unit = timedelta(days=1) if by_day else timedelta(seconds=1)
            else:
                unit = timedelta(days=rng.randint(1, 5)) if by_day else timedelta(minutes=rng.randint(15, 90))
            yield name, format_temporal(base + direction * unit, f.type)


def _by_date(rule, entity) -> bool:
    return {entity.field(rule["left"]).type, entity.field(rule["right"]).type} == {"date", "timestamp"}


def violate(rule, row, entity, schema, rng, children=(), others=(), just_outside=False):
    """(field, new value) breaking only this rule, with every field still valid, or None."""
    if not check(rule, row, entity, schema, children) or not evaluable(rule, row, entity, schema, children):
        return None
    for name, value in _candidates(rule, row, entity, schema, rng, children, just_outside):
        trial = {**row, name: value}
        if value is not None and problem(value, entity.field(name)):
            continue
        if check(rule, trial, entity, schema, children):
            continue
        if all(check(o, trial, entity, schema, children) for o in others if o["rule_id"] != rule["rule_id"]):
            return name, native_like(value_at(row, name), value, entity.field(name).type)
    return None


def applies(rule, row) -> bool:
    """Does the condition of a conditional_required rule hold for this row?"""
    return value_at(row, rule["when"]["field"]) in rule["when"]["in"]


def edge(rule, row, entity, field_name):
    """Value that puts the row exactly on the rule's limit (valid), or None."""
    if rule["type"] == "min_age" and field_name == rule["field"]:
        reference = parse_temporal(value_at(row, rule["reference"]), "date")
        return reference and _age_limit(reference, rule["years"]).isoformat()
    if rule["type"] == "compare" and field_name in (rule["left"], rule["right"]):
        other = rule["right"] if field_name == rule["left"] else rule["left"]
        f, g = entity.field(field_name), entity.field(other)
        value = parse_temporal(value_at(row, other), g.type)
        if value is None:
            return None
        strict = rule["operator"] in ("<", ">")
        if f.type == g.type:
            if strict:  # one step past the other value, on the side the operator allows
                after = (rule["operator"] == ">") == (field_name == rule["left"])
                value = value + step(f.type) if after else value - step(f.type)
            return format_temporal(value, f.type)
        if strict:
            return None
        if f.type == "timestamp":  # last second of the day keeps both <= and >= satisfied by date
            return value.isoformat() + "T23:59:59Z"
        return value.date().isoformat()
    if rule["type"] == "max_duration_minutes" and field_name in (rule["start"], rule["end"]):
        other = rule["start"] if field_name == rule["end"] else rule["end"]
        f = entity.field(field_name)
        value = parse_temporal(value_at(row, other), entity.field(other).type)
        if value is None or f.type != "timestamp":
            return None
        span = timedelta(minutes=rule["value"])  # exactly the longest duration allowed
        return format_temporal(value + span if field_name == rule["end"] else value - span, f.type)
    return None
