"""Small helpers about field values: parsing dates, and whether a value satisfies its field."""
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

TEXT_TYPES = {"string", "text", "category", "email", "url", "uuid"}
TS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_TS = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z", re.I)
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+\Z")
_URL = re.compile(r"https?://[^\s]+\Z")


def parse_date(text):
    """A date from ISO text, or from a real date or datetime (the generator's rows carry real ones)."""
    if isinstance(text, datetime):
        return text.date()
    if isinstance(text, date):
        return text
    if not isinstance(text, str) or not _DATE.match(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_timestamp(text):
    """A UTC timestamp (naive, as strptime gives) from ISO text ending in Z, or from a real datetime."""
    if isinstance(text, datetime):
        return text if text.tzinfo is None else text.astimezone(timezone.utc).replace(tzinfo=None)
    if not isinstance(text, str) or not _TS.match(text):
        return None
    try:
        return datetime.strptime(text, TS_FORMAT)
    except ValueError:
        return None


def parse_temporal(text, type_):
    return parse_date(text) if type_ == "date" else parse_timestamp(text)


def native_like(current, value, type_):
    """A valid date or timestamp given as ISO text, in the type the row already uses.

    Rows from the generator carry real date and datetime objects. A defect that keeps the value valid (a rule broken
    by moving a date, a boundary date) must not turn that cell into text, or the row mixes types."""
    if not isinstance(value, str):
        return value
    if type_ == "date" and isinstance(current, date) and not isinstance(current, datetime):
        return parse_date(value) or value
    if type_ == "timestamp" and isinstance(current, datetime):
        parsed = parse_timestamp(value)
        return value if parsed is None else parsed.replace(tzinfo=current.tzinfo or timezone.utc)
    return value


def time_key(value) -> str:
    """Sort key for a timestamp cell: real datetimes and ISO text order the same way; anything else sorts as text."""
    parsed = parse_timestamp(value)
    return parsed.strftime(TS_FORMAT) if parsed is not None else str(value if value is not None else "")


def format_temporal(value, type_) -> str:
    return value.isoformat() if type_ == "date" else value.strftime(TS_FORMAT)


def step(type_):
    return timedelta(days=1) if type_ == "date" else timedelta(seconds=1)


def quantize(value, f):
    if f.type == "integer":
        return int(value)
    return Decimal(str(value)).quantize(Decimal(1).scaleb(-(f.scale if f.scale is not None else 2)))


def problem(value, f):
    """Name of the check a present value fails, or None. Missing, null and blank report 'required'."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return "required" if f.required else None
    t = f.type
    if t == "integer" and (isinstance(value, bool) or not isinstance(value, int)):
        return "type"
    if t == "decimal" and (isinstance(value, bool) or not isinstance(value, (int, float, Decimal))):
        return "type"
    if t == "boolean" and not isinstance(value, bool):
        return "type"
    if t in TEXT_TYPES and not isinstance(value, str):
        return "type"
    if t in ("date", "timestamp"):
        parsed = parse_temporal(value, t)
        if parsed is None:
            return "type"
        for bound, below in ((f.min, True), (f.max, False)):
            if bound is not None:
                limit = parse_temporal(bound, t)
                if (parsed < limit) if below else (parsed > limit):
                    return "range"
        return None
    if (t == "uuid" and not _UUID.match(value)) or (t == "email" and not _EMAIL.match(value)) \
            or (t == "url" and not _URL.match(value)):
        return "type"
    if t == "category" and f.enum and value not in f.enum:
        return "enum"
    if t in ("integer", "decimal"):
        number = Decimal(str(value))
        if (f.min is not None and number < Decimal(str(f.min))) or (f.max is not None and number > Decimal(str(f.max))):
            return "range"
    if t == "array":
        if not isinstance(value, list):
            return "type"
        if (f.min_items is not None and len(value) < f.min_items) or (f.max_items is not None and len(value) > f.max_items):
            return "array_size"
        if f.items:
            return next((p for p in (problem(v, f.items) for v in value) if p), None)
    if t == "object" and not isinstance(value, dict):
        return "type"
    if isinstance(value, str):
        if f.enum and value not in f.enum:
            return "enum"
        if (f.min_length is not None and len(value) < f.min_length) or (f.max_length is not None and len(value) > f.max_length):
            return "length"
        if f.pattern and not re.search(f.pattern, value):
            return "pattern"
    return None


def get_path(row: dict, path: str):
    """(container, key) for a dotted path; container is None when a parent object is absent."""
    node, parts = row, path.split(".")
    for part in parts[:-1]:
        node = node.get(part) if isinstance(node, dict) else None
        if node is None:
            return None, parts[-1]
    return node, parts[-1]


def value_at(row: dict, path: str):
    node, key = get_path(row, path)
    return None if node is None else node.get(key)
