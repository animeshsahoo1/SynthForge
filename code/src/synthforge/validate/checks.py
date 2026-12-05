"""Schema, key, relationship, rule and outlier checks (root cause only)."""

import json
import re
import statistics
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from synthforge import rules as rule_functions

_INTEGER = re.compile(r"-?\d+", re.ASCII)
_DECIMAL = re.compile(r"-?\d+(\.\d+)?", re.ASCII)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", re.ASCII)
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_URL = re.compile(r"https?://\S+")
_BAD = object()


@dataclass(frozen=True)
class Finding:
    entity: str
    record_ref: str
    record_position: int
    check: str
    field: str = None
    value: str = None
    flag: bool = False

    def to_dict(self):
        return asdict(self)


def _parse(field, value, typed):
    """Parsed value, or _BAD. Typed formats must also use the native JSON type."""
    kind = field["type"]
    if kind == "integer":
        if typed:
            return value if type(value) is int else _BAD
        return int(value) if _INTEGER.fullmatch(str(value)) else _BAD
    if kind == "decimal":
        if typed:
            if type(value) not in (int, float, Decimal):
                return _BAD
        elif not _DECIMAL.fullmatch(str(value)):
            return _BAD
        parsed = Decimal(str(value))
        scale = field.get("scale")
        if not parsed.is_finite():
            return _BAD
        if scale is not None and parsed.as_tuple().exponent < -scale:
            try:
                if parsed != round(parsed, scale):
                    return _BAD
            except InvalidOperation:
                return _BAD
        return parsed
    if kind == "boolean":
        if typed:
            return value if type(value) is bool else _BAD
        if value not in ("true", "false"):
            return _BAD
        return value == "true"
    if kind == "array":
        return value if isinstance(value, list) else _BAD
    if kind == "object":
        return value if isinstance(value, dict) else _BAD
    if not isinstance(value, str):
        return _BAD
    try:
        if kind == "date":
            return date.fromisoformat(value) if _DATE.fullmatch(value) else _BAD
        if kind == "timestamp":
            if not _TIMESTAMP.fullmatch(value):
                return _BAD
            return datetime.fromisoformat(value[:-1] + "+00:00")
        if kind == "uuid":
            return value if str(uuid.UUID(value)) == value.lower() else _BAD
    except ValueError:
        return _BAD
    if kind == "email":
        return value if _EMAIL.fullmatch(value) else _BAD
    if kind == "url":
        return value if _URL.fullmatch(value) else _BAD
    return value


def _in_enum(field, value, parsed):
    """Text formats hold "1" or "true" where the schema's enum holds 1 or true."""
    if value in field["enum"]:
        return True
    if field["type"] == "decimal":
        return parsed in [Decimal(str(option)) for option in field["enum"]]
    return field["type"] in ("integer", "boolean") and parsed in field["enum"]


def _text(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _canonical(field, value):
    """One form per value, whichever format it was read from."""
    if rule_functions.is_empty(value) or value in ([], {}):
        return None
    kind = field.get("type", "string")
    if kind == "object" and isinstance(value, dict):
        return canonical_record(field["fields"], value) or None
    if kind == "array" and isinstance(value, list):
        return [_canonical(field.get("items", {}), item) for item in value]
    text = _text(value)
    parsed = _parse(field, text, False) if kind not in ("array", "object") else _BAD
    if parsed is _BAD:
        return text
    if kind in ("integer", "decimal"):
        return Decimal(parsed)
    return parsed


def canonical_record(fields, record):
    by_name = {f["name"]: f for f in fields}
    result = {k: _canonical(by_name.get(k, {}), v) for k, v in record.items()}
    return {k: v for k, v in result.items() if v is not None}


def _matches(pattern, value):
    # Python's "$" also matches before a final newline; schema patterns do not.
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        pattern = pattern[:-1] + r"\Z"
    return re.search(pattern, value) is not None


def _check_value(field, value, path, typed, out):
    """Append at most one (path, check, value): the first check that fails."""
    if rule_functions.is_empty(value):
        if field.get("required"):
            out.append((path, "required", value))
        return
    _check_present(field, value, path, typed, out)


def _check_present(field, value, path, typed, out):
    parsed = _parse(field, value, typed)
    if parsed is _BAD:
        out.append((path, "type", value))
        return
    kind = field["type"]
    if kind == "object":
        _check_record(field["fields"], value, typed, out, path + ".")
        return
    if kind == "array":
        if not field.get("min_items", 0) <= len(value) <= field.get("max_items", len(value)):
            out.append((path, "array_size", value))
            return
        if field.get("unique_items") and len({json.dumps(v, sort_keys=True, default=str) for v in value}) != len(value):
            out.append((path, "array_unique", value))
            return
        for item in value:
            before = len(out)
            if item is None:
                out.append((path, "type", item))
            else:
                _check_present(field.get("items", {"type": "string"}), item, path, typed, out)
            if len(out) > before:
                return
        return
    if "enum" in field and not _in_enum(field, value, parsed):
        out.append((path, "enum", value))
        return
    if isinstance(value, str):
        too_short = len(value) < field.get("min_length", 0)
        if too_short or len(value) > field.get("max_length", len(value)):
            out.append((path, "length", value))
            return
        if "pattern" in field and not _matches(field["pattern"], value):
            out.append((path, "pattern", value))
            return
    for limit in ("min", "max"):
        if limit not in field:
            continue
        bound = field[limit]
        bound = _parse(field, bound, False) if isinstance(bound, str) else Decimal(str(bound))
        if parsed < bound if limit == "min" else parsed > bound:
            out.append((path, "range", value))
            return


def _check_record(fields, record, typed, out, prefix=""):
    for field in fields:
        name = field["name"]
        _check_value(field, record.get(name), prefix + name, typed, out)
    known = {f["name"] for f in fields}
    out.extend((prefix + k, "unknown_field", record[k]) for k in record if k not in known)


def _key(record, names):
    """Comparable key tuple, or None when any part is null or blank."""
    values = [record.get(n) for n in names]
    if any(rule_functions.is_empty(v) for v in values):
        return None
    return tuple(str(v) for v in values)


def _fingerprint(record, ignored):
    return json.dumps({k: v for k, v in record.items() if k not in ignored},
                      sort_keys=True, default=str)


def validate_records(schema, data, typed, anomaly_checks=(), refs=None, variants=None):
    """All findings for {entity: records}.

    refs overrides the record references ({entity: [ref]}), for example API case
    ids. variants maps another schema version to its fields (pipeline drift).
    """
    entities = {e["name"]: e for e in schema["entities"]}
    relationships = {r["relationship_id"]: r for r in schema.get("relationships", [])}
    findings, skipped, bad_fields = [], set(), {}
    given, refs = refs or {}, {}

    def add(entity, index, check, field=None, value=None, flag=False):
        findings.append(Finding(
            entity, refs[entity][index], index + 1, check, field,
            None if value is None else str(value), flag))
        if not flag:
            bad_fields.setdefault((entity, index), set()).add(field)

    def usable(entity, index, fields):
        return ((entity, index) not in skipped
                and not bad_fields.get((entity, index), set()) & set(fields))

    # Per record: duplicates, keys, then fields.
    for name, records in data.items():
        entity = entities.get(name)
        if entity is None:
            continue
        primary = entity.get("primary_key", [])
        ignored = set(entity.get("stream", {}).get("delivery_fields", []))
        refs[name] = given.get(name) or [
            "|".join(str(r.get(k, "")) for k in primary) or str(i + 1)
            for i, r in enumerate(records)]
        version_field = entity.get("stream", {}).get("schema_version_field")
        copies, keys = set(), set()
        unique = {f["name"]: set() for f in entity["fields"]
                  if f.get("unique") and [f["name"]] != primary}
        for index, record in enumerate(records):
            copy = _fingerprint(record, ignored)
            if copy in copies:
                add(name, index, "duplicate_record")
                skipped.add((name, index))
                continue
            copies.add(copy)
            key = _key(record, primary) if primary else None
            if key is not None and key in keys:
                add(name, index, "primary_key_unique", "|".join(primary))
                skipped.add((name, index))
                continue
            keys.add(key)
            problems, fields = [], entity["fields"]
            version = record.get(version_field) if version_field else None
            if isinstance(version, str) and version != schema.get("schema_version"):
                # Report the drift once, then check against that version if known.
                add(name, index, "schema_conformance", version_field, version)
                fields = (variants or {}).get(version)
            if fields is not None:
                _check_record(fields, record, typed, problems)
            for path, check, value in problems:
                add(name, index, check, path, value)
            failed = {p[0] for p in problems}
            for field, seen in unique.items():
                value = _key(record, [field])
                if value is None or field in failed:
                    continue
                if value in seen:
                    add(name, index, "unique", field, record[field])
                seen.add(value)

    # Relationships.
    for rel in relationships.values():
        parent, child = rel["parent"], rel["child"]
        if parent not in data or child not in data:
            continue
        parent_keys = {_key(r, rel["parent_key"]) for r in data[parent]}
        child_unique = any(f.get("unique") and [f["name"]] == rel["child_key"]
                           for f in entities[child]["fields"])
        field = "|".join(rel["child_key"])
        seen = set()
        for index, record in enumerate(data[child]):
            key = _key(record, rel["child_key"])
            if key is None or not usable(child, index, [*rel["child_key"], field]):
                continue
            if key not in parent_keys:
                add(child, index, "referential_integrity", field, "|".join(key))
            elif rel["cardinality"] == "one_to_one" and not child_unique and key in seen:
                add(child, index, "cardinality", field, "|".join(key))
            seen.add(key)

    # Rules. Each runs only when every value it reads is valid.
    invalid_rows = set(bad_fields)
    for rule in schema.get("rules", []):
        name = rule["entity"]
        if name not in data:
            continue
        try:
            used = rule_functions.fields_used(rule)
        except ValueError:
            continue  # validate() reports unsupported rule types
        scale = next((f.get("scale", 2) for f in entities[name]["fields"]
                      if f["name"] == rule.get("target")), 2)
        rel, children_of = None, {}
        if rule["type"] == "derived_sum":
            rel = relationships[rule["relationship"]]
            if rel["child"] not in data:
                continue
            for index, record in enumerate(data[rel["child"]]):
                children_of.setdefault(_key(record, rel["child_key"]), []).append((index, record))
        broken = []
        for index, record in enumerate(data[name]):
            if not usable(name, index, used):
                continue
            children = None
            if rel:
                lines = children_of.get(_key(record, rel["parent_key"]), [])
                if any((rel["child"], i) in invalid_rows for i, _ in lines):
                    continue
                children = [r for _, r in lines]
            if not rule_functions.check(rule, record, children, scale):
                findings.append(Finding(
                    name, refs[name][index], index + 1, f"rule:{rule['rule_id']}",
                    rule.get("target") or rule.get("field") or rule.get("left")
                    or rule.get("end")))
                broken.append((name, index))
        # A sum over lines that break a rule is skipped too (rules run in schema order).
        invalid_rows.update(broken)

    # Outliers: valid but unusual, so a flag.
    for setting in anomaly_checks:
        name, field = setting.get("entity"), setting.get("field")
        if setting.get("check") != "outlier" or name not in data:
            continue
        values = []
        for index, record in enumerate(data[name]):
            value = rule_functions.number(record.get(field))
            if value is not None and value.is_finite() and usable(name, index, [field]):
                values.append((index, value))
        if len(values) < 4:
            continue
        q1, _, q3 = statistics.quantiles([v for _, v in values], n=4, method="inclusive")
        spread = (q3 - q1) * Decimal(str(setting.get("k", 3)))
        for index, value in values:
            if value < q1 - spread or value > q3 + spread:
                add(name, index, "outlier", field, value, flag=True)

    return findings
