"""Turn Python values into text the same way in every writer.

Conventions follow the organisers' How_To_Use_Data.md (Part C):
dates YYYY-MM-DD, timestamps UTC YYYY-MM-DDThh:mm:ssZ, booleans true/false,
decimals keep the scale they were generated with in text formats and become plain
numbers in JSON, null is an empty CSV cell, arrays are joined with the field's
csv_delimiter, nested objects become dotted columns.

Writers never repair values: a deliberately broken value (wrong type, extra decimal
places, a string in a number field) is written exactly as it was injected.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Iterator, Mapping, Sequence

DEFAULT_ARRAY_DELIMITER = "|"


def is_meta_key(key: str) -> bool:
    """Row keys starting with '_' are runner metadata (_row_id, _position, ...), never written."""
    return key.startswith("_")


def decimal_text(value: Decimal) -> str:
    """Decimal as plain text, keeping its exponent (Decimal('12.50') -> '12.50')."""
    if not value.is_finite():
        return str(value)
    return format(value, "f")


def decimal_json(value: Decimal) -> str:
    """Decimal as a JSON number written like a float: Decimal('12.50') -> 12.5,
    Decimal('3.00') -> 3.0 (matches the organisers' sample packs), digits never lost."""
    if not value.is_finite():
        return json.dumps(str(value))
    text = format(value.normalize(), "f")
    if text == "-0":
        text = "0"
    return text if "." in text else text + ".0"


def timestamp_text(value: datetime) -> str:
    if value.tzinfo is None:
        return value.isoformat()
    utc = value.astimezone(timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%S") + (
        f".{utc.microsecond:06d}".rstrip("0") if utc.microsecond else ""
    ) + "Z"


def scalar_text(value: Any) -> str:
    """Text for one value in CSV, SQL and similar formats. None -> ''."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return decimal_text(value)
    if isinstance(value, datetime):
        return timestamp_text(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float, str)):
        return value if isinstance(value, str) else repr(value)
    if isinstance(value, (Mapping, list, tuple)):
        return to_json(value)
    return str(value)


def array_text(value: Sequence[Any], delimiter: str) -> str:
    parts = []
    for item in value:
        parts.append(to_json(item) if isinstance(item, (Mapping, list, tuple)) else scalar_text(item))
    return delimiter.join(parts)


# ---------------------------------------------------------------------------
# JSON: our own serializer, because the standard library cannot write a Decimal
# as an exact JSON number. Layout matches json.dumps(indent=2, ensure_ascii=False).
# ---------------------------------------------------------------------------

def to_json(value: Any, indent: int | None = None) -> str:
    return "".join(_iter_json(value, indent, 0))


def _iter_json(value: Any, indent: int | None, level: int) -> Iterator[str]:
    if value is None:
        yield "null"
    elif isinstance(value, bool):
        yield "true" if value else "false"
    elif isinstance(value, Decimal):
        yield decimal_json(value)
    elif isinstance(value, int):
        yield str(value)
    elif isinstance(value, float):
        yield json.dumps(value) if value == value and value not in (float("inf"), float("-inf")) else json.dumps(repr(value))
    elif isinstance(value, str):
        yield json.dumps(value, ensure_ascii=False)
    elif isinstance(value, datetime):
        yield json.dumps(timestamp_text(value))
    elif isinstance(value, date):
        yield json.dumps(value.isoformat())
    elif isinstance(value, Mapping):
        items = [(k, v) for k, v in value.items() if not (isinstance(k, str) and is_meta_key(k))]
        if not items:
            yield "{}"
            return
        if indent is None:
            yield "{"
            for i, (k, v) in enumerate(items):
                if i:
                    yield ", "
                yield json.dumps(str(k), ensure_ascii=False)
                yield ": "
                yield from _iter_json(v, None, level + 1)
            yield "}"
        else:
            pad = "\n" + " " * (indent * (level + 1))
            yield "{"
            for i, (k, v) in enumerate(items):
                yield ("," if i else "") + pad
                yield json.dumps(str(k), ensure_ascii=False)
                yield ": "
                yield from _iter_json(v, indent, level + 1)
            yield "\n" + " " * (indent * level) + "}"
    elif isinstance(value, (list, tuple)):
        if not value:
            yield "[]"
            return
        if indent is None:
            yield "["
            for i, v in enumerate(value):
                if i:
                    yield ", "
                yield from _iter_json(v, None, level + 1)
            yield "]"
        else:
            pad = "\n" + " " * (indent * (level + 1))
            yield "["
            for i, v in enumerate(value):
                yield ("," if i else "") + pad
                yield from _iter_json(v, indent, level + 1)
            yield "\n" + " " * (indent * level) + "]"
    else:
        yield json.dumps(str(value), ensure_ascii=False)
