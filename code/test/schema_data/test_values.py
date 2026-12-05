"""Value generators: every value has the right Python type and obeys its field's limits."""

import re
from datetime import date, datetime
from decimal import Decimal

import pytest

from synthforge.generate.pattern import generate_from_pattern
from synthforge.generate.values import make_value
from synthforge.model import FieldSpec
from synthforge.rng import stream

N = 300  # draws per check


def draws(spec_dict, n=N, **kw):
    spec = FieldSpec.model_validate(spec_dict)
    rng = stream(1, "values", spec.type)
    return [make_value(spec, rng, **kw) for _ in range(n)]


def test_integer_stays_inside_min_max():
    """Integers are ints within [min, max], and both ends are reachable."""
    vals = draws({"type": "integer", "min": 1, "max": 3})
    assert all(type(v) is int and 1 <= v <= 3 for v in vals)
    assert set(vals) == {1, 2, 3}


def test_decimal_is_decimal_with_scale_and_range():
    """Decimals use the field's scale and respect the range after rounding."""
    vals = draws({"type": "decimal", "min": 0.5, "max": 999.99, "scale": 2})
    assert all(isinstance(v, Decimal) and Decimal("0.5") <= v <= Decimal("999.99") for v in vals)
    assert all(v == v.quantize(Decimal("0.01")) for v in vals)


def test_decimal_range_narrower_than_a_unit_edge_case():
    """A range holding exactly one representable value always returns it."""
    assert set(draws({"type": "decimal", "min": 1.0, "max": 1.004, "scale": 2})) == {Decimal("1.00")}


def test_boolean_follows_default_most_of_the_time():
    """A boolean with default False is False most of the time but not always."""
    vals = draws({"type": "boolean", "default": False}, n=1000)
    assert all(isinstance(v, bool) for v in vals)
    assert 0.85 < vals.count(False) / len(vals) < 0.95


def test_category_picks_from_enum():
    """A category value always comes from the enum."""
    assert set(draws({"type": "category", "enum": ["A", "B"]})) == {"A", "B"}


def test_string_pattern_is_matched():
    """A string with a pattern fully matches it."""
    vals = draws({"type": "string", "pattern": "^SUP-[0-9]{3}$"})
    assert all(re.fullmatch(r"SUP-[0-9]{3}", v) for v in vals)


def test_person_name_satisfies_pattern_and_length():
    """A semantic name respects the field's pattern and max_length."""
    spec = {"type": "string", "min_length": 1, "max_length": 80,
            "pattern": "^[A-Za-z][A-Za-z .'-]*$", "semantic_type": "person.full_name"}
    assert all(re.fullmatch(spec["pattern"], v) and len(v) <= 80 for v in draws(spec))


def test_plain_string_respects_length():
    """With no pattern or hint, a string is within min_length and max_length."""
    assert all(3 <= len(v) <= 5 for v in draws({"type": "string", "min_length": 3, "max_length": 5}))


def test_date_range_and_narrowing():
    """Dates fall in the schema range, and the config's date range narrows it."""
    spec = {"type": "date", "min": "2026-01-01", "max": "2026-12-31"}
    assert all(isinstance(v, date) and not isinstance(v, datetime) for v in draws(spec))
    narrow = draws(spec, bounds=("2026-03-01", "2026-03-05"))
    assert all(date(2026, 3, 1) <= v <= date(2026, 3, 5) for v in narrow)


def test_timestamp_is_utc():
    """Timestamps are timezone-aware UTC datetimes."""
    vals = draws({"type": "timestamp", "min": "2026-01-01", "max": "2026-01-02"})
    assert all(v.tzinfo is not None and v.utcoffset().total_seconds() == 0 for v in vals)


def test_uuid_email_url_shapes():
    """uuid is a version-4 string; email and url use the reserved example domains."""
    assert all(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", v)
               for v in draws({"type": "uuid"}))
    assert all(re.fullmatch(r"[a-z]+\.[a-z]+\.\d+@example\.test", v) for v in draws({"type": "email"}))
    assert all(re.fullmatch(r"https://[a-z0-9-]+\.example\.com", v) for v in draws({"type": "url"}))


def test_same_stream_same_values():
    """The same seeded stream reproduces the same values."""
    spec = {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{4}$"}
    assert draws(spec) == draws(spec)


def test_containers_are_not_built_by_make_value():
    """Arrays and objects need the row builder (nesting and distributions); make_value says so, not a wrong value."""
    spec = FieldSpec.model_validate({"type": "array", "items": {"type": "integer"}})
    with pytest.raises(NotImplementedError, match="container"):
        make_value(spec, stream(1))


@pytest.mark.parametrize("pattern", [r"^CP-[0-9]{6}$", r"^[A-Z0-9]{2,8}$", r"^\+1-555-01[0-9]{2}$", r"^(AB|CD)x?$"])
def test_pattern_generator_matches(pattern):
    """Sample-pack patterns, plus an alternation, always match their own regex."""
    rng = stream(1, "pattern")
    assert all(re.fullmatch(pattern, generate_from_pattern(pattern, rng)) for _ in range(100))
