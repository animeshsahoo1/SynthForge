"""Development switch: hand out rows the way the generator (module 1) does.

Module 1's rows carry real ``date`` and ``datetime`` objects and the tags ``_row_id`` and ``_position``. The stand-in
readers rebuild rows from the organisers' files, where dates are text and there are no tags. With ``NATIVE`` on, they
convert, so the whole engine can be tested on both shapes (``code/test/defects/conftest.py`` runs every test twice).
"""
from datetime import timezone

from ..fields import parse_date, parse_timestamp

NATIVE = False


def native_value(value, f):
    """One value in the generator's type: ISO text becomes a date or a UTC datetime; objects and arrays recurse."""
    if value is None or isinstance(value, bool):
        return value
    if f.type == "date" and isinstance(value, str):
        return parse_date(value) or value
    if f.type == "timestamp" and isinstance(value, str):
        parsed = parse_timestamp(value)
        return value if parsed is None else parsed.replace(tzinfo=timezone.utc)
    if f.type == "object" and isinstance(value, dict):
        return {k: native_value(v, next((g for g in f.fields if g.name == k), f)) if any(g.name == k for g in f.fields) else v
                for k, v in value.items()}
    if f.type == "array" and isinstance(value, list) and f.items:
        return [native_value(v, f.items) for v in value]
    return value


def native_row(row: dict, entity, tag: str | None = None, position: int | None = None) -> dict:
    """The row with generator-typed values and, if ``tag`` is given, the generator's ``_row_id`` and ``_position``."""
    names = {f.name: f for f in entity.fields}
    out = {k: native_value(v, names[k]) if k in names else v for k, v in row.items()}
    if tag is not None:
        out["_row_id"], out["_position"] = tag, position
    return out


def native_rows(rows: list, entity) -> list:
    if not NATIVE:
        return rows
    return [native_row(r, entity, f"{entity.name}:{i}", i) for i, r in enumerate(rows, 1)]
