"""Text form of values in the ledger, following the sample conventions."""
import json
from datetime import datetime, timezone
from decimal import Decimal

NULL = "<null>"
ABSENT = "<absent>"
_MISSING = object()


def format_value(value, f=None) -> str:
    if value is _MISSING:
        return ABSENT
    if value is None:
        return NULL
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        utc = value.astimezone(timezone.utc) if value.tzinfo else value
        return utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, Decimal) and f is not None and f.scale is not None:
        return f"{value:.{f.scale}f}"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def format_field(row: dict, name: str, f=None) -> str:
    """Format row[name]; a missing key is <absent>."""
    return format_value(row.get(name, _MISSING), f)


def record_ref(row: dict, entity) -> str:
    return "|".join(format_value(row.get(k)) for k in entity.primary_key)
