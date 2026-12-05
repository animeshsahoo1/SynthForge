"""Test-only checker, written apart from the engine, standing in for person 4's validator. Never shipped.

findings(schema, rows) -> sorted list of (entity, row index, check), root cause only.
"""
import json
import re
import statistics
from datetime import date, datetime, timezone
from decimal import Decimal

from synthforge.defects.adapters import rules


def as_text(value):
    """A real date or datetime as the ISO text the files hold; anything else unchanged."""
    if isinstance(value, datetime):
        value = value.astimezone(timezone.utc) if value.tzinfo else value
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.isoformat()
    return value


def field_check(value, f):
    value = as_text(value)
    if value is None or (isinstance(value, str) and not value.strip()):
        return "required" if f.required else None
    t = f.type
    try:
        if t == "integer":
            if not isinstance(value, int):
                return "type"
        elif t == "decimal":
            if isinstance(value, str):
                return "type"
        elif t == "boolean":
            if not isinstance(value, bool):
                return "type"
        elif t == "date":
            if not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
                return "type"
            date.fromisoformat(value)
        elif t == "timestamp":
            datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        elif t == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            return "type"
        elif t == "uuid" and not re.fullmatch(r"[0-9a-fA-F-]{36}", value):
            return "type"
        elif t == "url" and not re.match(r"https?://\S+$", value):
            return "type"
    except ValueError:
        return "type"
    if t == "array":
        if len(value) < (f.min_items or 0) or (f.max_items is not None and len(value) > f.max_items):
            return "array_size"
        return next(filter(None, (field_check(v, f.items) for v in value)), None)
    if f.enum and value not in f.enum:
        return "enum"
    if t in ("integer", "decimal", "date", "timestamp"):
        low = value if t in ("date", "timestamp") else Decimal(str(value))
        for bound, bad in ((f.min, lambda a, b: a < b), (f.max, lambda a, b: a > b)):
            if bound is not None and bad(low, bound if t in ("date", "timestamp") else Decimal(str(bound))):
                return "range"
        return None
    if isinstance(value, str):
        if len(value) < (f.min_length or 0) or (f.max_length is not None and len(value) > f.max_length):
            return "length"
        if f.pattern and not re.search(f.pattern, value):
            return "pattern"
    return None


def _walk(row, fields, prefix=""):
    for f in fields:
        value = row.get(f.name)
        if f.type == "object" and isinstance(value, dict):
            yield from _walk(value, f.fields, f"{prefix}{f.name}.")
        else:
            yield f"{prefix}{f.name}", field_check(value, f)


def findings(schema, rows):
    found = []
    duplicates = set()  # rows reported only once, as a repeat
    for e in schema.entities:
        seen, keys, uniques = set(), set(), {}
        for i, row in enumerate(rows.get(e.name, [])):
            whole = json.dumps({k: v for k, v in row.items() if not k.startswith("_")}, sort_keys=True, default=str)  # files carry no _ tags
            key = tuple(str(row.get(k)) for k in e.primary_key)
            if whole in seen:
                found.append((e.name, i, "duplicate_record"))
                duplicates.add((e.name, i))
                continue
            seen.add(whole)
            if e.primary_key and key in keys:
                found.append((e.name, i, "primary_key_unique"))
                duplicates.add((e.name, i))
                continue
            keys.add(key)
            for _, check in _walk(row, e.fields):
                if check:
                    found.append((e.name, i, check))
            for f in e.fields:
                if f.unique and row.get(f.name) is not None:
                    if row[f.name] in uniques.setdefault(f.name, set()):
                        found.append((e.name, i, "unique"))
                    uniques[f.name].add(row[f.name])
    for rel in schema.relationships:
        parents = {tuple(r.get(k) for k in rel.parent_key) for r in rows[rel.parent]}
        for i, row in enumerate(rows[rel.child]):
            key = tuple(row.get(k) for k in rel.child_key)
            bad_key = any(field_check(row.get(k), schema.entity(rel.child).field(k)) for k in rel.child_key)
            if (rel.child, i) not in duplicates and not bad_key and None not in key and key not in parents:
                found.append((rel.child, i, "referential_integrity"))
    flagged = {(entity, i) for entity, i, _ in found}
    for rule in sorted(schema.rules, key=lambda r: r["type"] == "derived_sum"):  # sums last
        flagged |= {(entity, i) for entity, i, _ in found}  # a line with a rule finding also skips its sum
        e = schema.entity(rule["entity"])
        for i, row in enumerate(rows.get(e.name, [])):
            if (e.name, i) in duplicates:
                continue
            children = []
            if rule["type"] == "derived_sum":
                rel = schema.relationship(rule["relationship"])
                mine = [j for j, c in enumerate(rows[rel.child])
                        if all(c.get(a) == row.get(b) for a, b in zip(rel.child_key, rel.parent_key))]
                if any((rel.child, j) in flagged for j in mine) or (e.name, i) in flagged and \
                        field_check(row.get(rule["target"]), e.field(rule["target"])):
                    continue
                children = [rows[rel.child][j] for j in mine]
            if not rules.check(rule, row, e, schema, children):
                found.append((e.name, i, f"rule:{rule['rule_id']}"))
    return sorted(found)


def outliers(rows, entity, name, k=3):
    values = [r[name] for r in rows[entity] if isinstance(r.get(name), (int, Decimal))
              and not isinstance(r.get(name), bool)]
    q1, _, q3 = statistics.quantiles(list(map(float, values)), n=4, method="inclusive")
    return [i for i, r in enumerate(rows[entity]) if isinstance(r.get(name), (int, Decimal))
            and not q1 - k * (q3 - q1) <= float(r[name]) <= q3 + k * (q3 - q1)]
