"""Cross-field and derived rules: check, violate, enforce.

Rules are the dicts in the canonical schema's ``rules`` list. Rows may hold
native values (Decimal, date) or their text form; the text form is kept on write.
``children`` is only used by derived_sum.

status_dependent: ``{"field": "status", "cases": [{"in": [...], "required": [...], "empty": [...],
"allowed": {"other_field": [...]}}]}``. A row whose ``field`` value is in a case's ``in`` must have every
``required`` field filled, every ``empty`` field empty and each ``allowed`` field set to a listed value.
Every matching case applies; a row that matches no case is unconstrained.
"""

import operator
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

OPERATORS = {">=": operator.ge, ">": operator.gt, "<=": operator.le,
             "<": operator.lt, "==": operator.eq, "!=": operator.ne}


def is_empty(value):
    return value is None or (isinstance(value, str) and not value.strip())


def number(value):
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def moment(value):
    """date or aware datetime from a native or ISO text value, else None."""
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        if "T" not in value:
            return date.fromisoformat(value)
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _as_date(value):
    return value.date() if isinstance(value, datetime) else value


def _comparable(left, right):
    a, b = moment(left), moment(right)
    if a is not None and b is not None:
        # A timestamp compared with a date is compared by date.
        if isinstance(a, datetime) != isinstance(b, datetime):
            return _as_date(a), _as_date(b)
        return a, b
    a, b = number(left), number(right)
    if a is None and b is None:
        return str(left), str(right)
    return a, b


def _like(template, value):
    """Return value in the same representation as template."""
    if not isinstance(template, str):
        return float(value) if isinstance(template, float) else value
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(value)


def _years_before(day, years):
    if day.year - years < date.min.year:
        return date.min
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def _expected(rule, row, children, scale):
    if rule["type"] == "derived_product":
        values = [number(row.get(name)) for name in rule["operands"]]
        if any(v is None for v in values):
            return None
        result = Decimal(1)
        for value in values:
            result *= value
    else:
        values = [number(child.get(rule["child_field"])) for child in children or []]
        if any(v is None for v in values):
            return None
        result = sum(values, Decimal(0))
    try:
        return result.quantize(Decimal(1).scaleb(-scale), rounding=ROUND_HALF_UP)
    except InvalidOperation:  # too large to hold at this scale
        return None


def status_shape(rule):
    """(status field, cases) of a status_dependent rule. Also accepts the short form
    ``{"field": "kwh", "when": {"field": "status", "in": ["OUTAGE"]}, "value": 0}`` (kwh is 0 during OUTAGE)."""
    if "cases" not in rule and isinstance(rule.get("when"), dict) and "value" in rule:
        when = rule["when"]
        return when.get("field"), [{"in": list(when.get("in", [])), "allowed": {rule.get("field"): [rule["value"]]}}]
    return rule.get("field"), rule.get("cases")


def status_cases(rule, row):
    """The cases of a status_dependent rule that apply to row."""
    field, cases = status_shape(rule)
    status = row.get(field)
    return [case for case in cases if status in case.get("in", [])]


def status_problems(rule, row):
    """(field, what) pairs that break a status_dependent rule on row; empty when it holds."""
    found = []
    for case in status_cases(rule, row):
        found += [(name, "required") for name in case.get("required", []) if is_empty(row.get(name))]
        found += [(name, "empty") for name in case.get("empty", []) if not is_empty(row.get(name))]
        found += [(name, "allowed") for name, values in case.get("allowed", {}).items()
                  if not is_empty(row.get(name)) and row.get(name) not in values]
    return found


def _status_fields(rule):
    field, cases = status_shape(rule)
    names = [field]
    for case in cases:
        names += list(case.get("required", [])) + list(case.get("empty", [])) + list(case.get("allowed", {}))
    return list(dict.fromkeys(names))


def fields_used(rule):
    """Fields of the rule's own entity that the rule reads."""
    kind = rule["type"]
    if kind == "status_dependent":
        return _status_fields(rule)
    if kind == "compare":
        return [rule["left"], rule["right"]]
    if kind == "derived_product":
        return [rule["target"], *rule["operands"]]
    if kind == "derived_sum":
        return [rule["target"]]
    if kind == "conditional_required":
        return [rule["when"]["field"], rule["field"]]
    if kind == "min_age":
        return [rule["field"], rule["reference"]]
    if kind == "max_duration_minutes":
        return [rule["start"], rule["end"]]
    raise ValueError(f"unsupported rule type: {kind}")


def check(rule, row, children=None, scale=2):
    """True when the rule holds or cannot be applied to this row."""
    kind = rule["type"]
    if kind == "status_dependent":
        return not status_problems(rule, row)
    if kind == "conditional_required":
        empty = is_empty(row.get(rule["field"]))
        if row.get(rule["when"]["field"]) in rule["when"]["in"]:
            return not empty
        return empty or rule.get("otherwise") != "must_be_empty"
    if any(is_empty(row.get(name)) for name in fields_used(rule)):
        return True
    if kind == "compare":
        a, b = _comparable(row[rule["left"]], row[rule["right"]])
        return a is None or b is None or OPERATORS[rule["operator"]](a, b)
    if kind in ("derived_product", "derived_sum"):
        expected = _expected(rule, row, children, scale)
        return expected is None or number(row[rule["target"]]) == expected
    if kind == "min_age":
        born, on = moment(row[rule["field"]]), moment(row[rule["reference"]])
        if born is None or on is None:
            return True
        return _as_date(born) <= _years_before(_as_date(on), rule["years"])
    start, end = moment(row[rule["start"]]), moment(row[rule["end"]])
    if start is None or end is None:
        return True
    return end - start <= timedelta(minutes=rule["value"])


def _violate(rule, row, children=None, scale=2):
    kind = rule["type"]
    if kind == "status_dependent":
        if status_problems(rule, row):
            return None
        for case in status_cases(rule, row):
            for name in case.get("required", []):  # a required value removed
                original, row[name] = row[name], None
                return name, original, None
        status, cases = status_shape(rule)
        for case in cases:  # or a status whose case this row breaks
            for value in case["in"]:
                if value != row.get(status) and status_problems(rule, {**row, status: value}):
                    original, row[status] = row[status], value
                    return status, original, value
        return None
    if kind == "conditional_required":
        field = rule["field"]
        required = row.get(rule["when"]["field"]) in rule["when"]["in"]
        if not required or is_empty(row.get(field)):
            return None
        original, row[field] = row[field], None
        return field, original, None
    if any(is_empty(row.get(name)) for name in fields_used(rule)):
        return None

    if kind in ("derived_product", "derived_sum"):
        field = rule["target"]
        expected = _expected(rule, row, children, scale)
        if expected is None:
            return None
        new = expected + Decimal(1).scaleb(-scale)
    elif kind == "compare":
        field = rule["left"]
        direction = {">=": -1, "<=": 1, "==": 1}.get(rule["operator"], 0)
        other = row[rule["right"]]
        when = moment(other)
        if when is None:
            new = number(other) + direction
        else:
            current = moment(row[field])
            day = _as_date(when) + timedelta(days=direction)
            if not isinstance(current, datetime):
                new = day
            elif isinstance(when, datetime):
                new = when + timedelta(seconds=direction)
            else:
                new = datetime.combine(day, current.timetz())
    elif kind == "min_age":
        field = rule["field"]
        on = _as_date(moment(row[rule["reference"]]))
        new = _years_before(on, rule["years"]) + timedelta(days=1)
    else:
        field = rule["end"]
        new = moment(row[rule["start"]]) + timedelta(minutes=rule["value"] + 1)

    original = row[field]
    row[field] = _like(original, new)
    return field, original, row[field]


def violate(rule, row, children=None, scale=2):
    """Break the rule by changing one field of row.

    Returns (field, original, injected), or None when this row cannot be broken
    this way. Field limits (min/max) are the caller's job: a value outside them
    is reported as ``range`` and the rule is then skipped.
    """
    try:
        return _violate(rule, row, children, scale)
    except (OverflowError, TypeError):  # past the calendar, or not orderable
        return None


def definition_problem(rule, relationships=()):
    """Why a schema rule cannot be evaluated, or None."""
    needed = {
        "compare": ["left", "operator", "right"],
        "derived_product": ["target", "operands"],
        "derived_sum": ["target", "relationship", "child_field"],
        "conditional_required": ["field", "when"],
        "min_age": ["field", "reference", "years"],
        "max_duration_minutes": ["start", "end", "value"],
    }
    kind = rule.get("type")
    if kind == "status_dependent":
        return _status_definition_problem(rule)
    if kind not in needed:
        return f"unsupported rule type: {kind}"
    missing = [key for key in needed[kind] if key not in rule]
    if missing:
        return f"missing {', '.join(missing)}"
    if kind == "compare" and rule["operator"] not in OPERATORS:
        return f"unknown operator: {rule['operator']}"
    if kind == "derived_sum" and rule["relationship"] not in relationships:
        return f"unknown relationship: {rule['relationship']}"
    if kind == "conditional_required" and not {"field", "in"} <= set(rule["when"]):
        return "when needs field and in"
    return None


def _status_definition_problem(rule):
    field, cases = status_shape(rule)
    if not isinstance(field, str):
        return "missing field"
    if not isinstance(cases, list) or not cases:
        return "missing cases"
    for n, case in enumerate(cases):
        if not isinstance(case, dict) or not isinstance(case.get("in"), list) or not case["in"]:
            return f"cases[{n}] needs a non-empty 'in' list"
        if not any(case.get(k) for k in ("required", "empty", "allowed")):
            return f"cases[{n}] needs required, empty or allowed"
        for key in ("required", "empty"):
            if not isinstance(case.get(key, []), list) or not all(isinstance(x, str) for x in case.get(key, [])):
                return f"cases[{n}].{key} must be a list of field names"
        allowed = case.get("allowed", {})
        if not isinstance(allowed, dict) or not all(isinstance(v, list) and v for v in allowed.values()):
            return f"cases[{n}].allowed must map field names to non-empty value lists"
        if set(case.get("required", [])) & set(case.get("empty", [])):
            return f"cases[{n}]: a field cannot be both required and empty"
        if field in set(case.get("required", [])) | set(case.get("empty", [])) | set(allowed):
            return f"cases[{n}] constrains the status field itself"
    return None


def enforce(rule, row, children=None, scale=2):
    """Change row so the rule holds. Used on clean data and after anomalies."""
    kind = rule["type"]
    if kind == "status_dependent":
        # A required but empty value has to come from the generator, as for conditional_required.
        for case in status_cases(rule, row):
            for name in case.get("empty", []):
                row[name] = None
            for name, values in case.get("allowed", {}).items():
                if not is_empty(row.get(name)) and row.get(name) not in values:
                    row[name] = values[0]
        return
    if kind in ("derived_product", "derived_sum"):
        expected = _expected(rule, row, children, scale)
        if expected is not None:
            row[rule["target"]] = _like(row.get(rule["target"], expected), expected)
    elif kind == "conditional_required":
        # A required but empty value has to come from the generator.
        required = row.get(rule["when"]["field"]) in rule["when"]["in"]
        if not required and rule.get("otherwise") == "must_be_empty":
            row[rule["field"]] = None
    elif not check(rule, row):
        if kind == "compare":
            row[rule["left"]] = row[rule["right"]]
            if not check(rule, row):
                raise ValueError(f"cannot enforce comparison {rule['rule_id']}")
        elif kind == "min_age":
            on = _as_date(moment(row[rule["reference"]]))
            row[rule["field"]] = _like(row[rule["field"]], _years_before(on, rule["years"]))
        else:
            end = moment(row[rule["start"]]) + timedelta(minutes=rule["value"])
            row[rule["end"]] = _like(row[rule["end"]], end)
