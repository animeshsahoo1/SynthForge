"""Distributions shape values as configured: weights, mean, skew, exact sequence, time grid."""

import statistics
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from synthforge.generate.distributions import generate_value
from synthforge.model import Distribution, FieldSpec
from synthforge.rng import stream

N = 4000


def spec(**kw):
    return FieldSpec.model_validate(kw)


def dist(**kw):
    return Distribution.model_validate(kw)


def draws(s, d, n=N):
    rng = stream(7, "dist")
    return [generate_value(s, rng, d, index=i) for i in range(n)]


def test_no_distribution_falls_back_to_uniform_values():
    """With no distribution, the field is still generated within its own limits."""
    vals = draws(spec(type="integer", min=1, max=3), None, 200)
    assert set(vals) == {1, 2, 3}


def test_weighted_matches_weights():
    """Each option appears in proportion to its weight (P02 orders.status)."""
    w = {"NEW": 10, "PAID": 15, "SHIPPED": 20, "DELIVERED": 45, "CANCELLED": 10}
    vals = draws(spec(type="category", enum=list(w)), dist(type="weighted", weights=w))
    share = {k: v / N for k, v in Counter(vals).items()}
    assert all(abs(share[k] - w[k] / 100) < 0.03 for k in w)


def test_weighted_keys_are_converted_to_the_field_type():
    """Numeric keys such as tags.count come back as ints; an empty-string key stays ''."""
    ints = draws(spec(type="integer"), dist(type="weighted", weights={"0": 50, "1": 35, "2": 15}), 300)
    assert set(ints) <= {0, 1, 2} and all(type(v) is int for v in ints)
    text = draws(spec(type="category", enum=["", "NONE"]), dist(type="weighted", weights={"": 20, "NONE": 40}), 300)
    assert set(text) == {"", "NONE"}


def test_normal_centres_on_mean_and_stays_in_range():
    """P02 unit_price: values are Decimals near the mean and inside [1.5, 180]."""
    vals = draws(spec(type="decimal", scale=2),
                 dist(type="normal", mean=45, stddev=30, min=1.5, max=180))
    assert all(isinstance(v, Decimal) and Decimal("1.5") <= v <= Decimal("180") for v in vals)
    assert 40 < statistics.mean(float(v) for v in vals) < 55  # clipping at the low end lifts it a little


def test_normal_with_impossible_range_clamps_instead_of_hanging():
    """A mean far outside [min, max] still returns an in-range value."""
    vals = draws(spec(type="integer"), dist(type="normal", mean=1000, stddev=1, min=0, max=10), 20)
    assert all(0 <= v <= 10 for v in vals)


def test_sequential_is_exact_and_needs_no_randomness():
    """customer_no is start + index * step, the same whatever the stream."""
    s, d = spec(type="integer"), dist(type="sequential", start=100001, step=1)
    assert [generate_value(s, stream(1), d, index=i) for i in range(3)] == [100001, 100002, 100003]
    assert generate_value(s, stream(99), d, index=2) == 100003


def test_skewed_prefers_small_values():
    """order_items.quantity (decay 0.55): 1 is the most common, 4 the least, ratio near the decay."""
    c = Counter(draws(spec(type="integer"), dist(type="skewed", min=1, max=4, decay=0.55)))
    assert c[1] > c[2] > c[3] > c[4] > 0
    assert 0.45 < c[2] / c[1] < 0.65


def test_uniform_time_grid():
    """P04 start_time: every value is inside the window and on the 30-minute grid, UTC."""
    d = dist(type="uniform", start="2026-12-01T08:00:00Z", end="2026-12-20T16:00:00Z", step_minutes=30)
    vals = draws(spec(type="timestamp"), d, 300)
    lo, hi = datetime(2026, 12, 1, 8, tzinfo=timezone.utc), datetime(2026, 12, 20, 16, tzinfo=timezone.utc)
    assert all(lo <= v <= hi and (v - lo) % timedelta(minutes=30) == timedelta(0) for v in vals)


def test_uniform_min_max_override_the_schema():
    """A distribution's own min/max narrow the schema's range."""
    vals = draws(spec(type="integer", min=0, max=1000), dist(type="uniform", min=5, max=7), 200)
    assert set(vals) == {5, 6, 7}


def test_same_stream_same_draws():
    """Distributions are reproducible for a fixed seed."""
    s, d = spec(type="integer"), dist(type="skewed", min=1, max=4, decay=0.55)
    assert draws(s, d, 50) == draws(s, d, 50)


def test_optional_parent_is_not_a_value_distribution():
    """optional_parent belongs to the relationships code and says so."""
    with pytest.raises(ValueError):
        generate_value(spec(type="uuid"), stream(1), dist(type="optional_parent", relationship="REL1", null_rate=0.1))


# ---- the field's own limits always win ----------------------------------------------------------

def test_distribution_never_goes_outside_the_fields_limits():
    """Normal, uniform and skewed with wider bounds, or fractional field bounds, stay inside the field's range."""
    wide = spec(type="integer", min=1, max=5)
    for d in (dist(type="normal", mean=3, stddev=9, min=-50, max=50), dist(type="uniform", min=-50, max=50),
              dist(type="skewed", min=-5, max=50, decay=0.9)):
        assert all(1 <= v <= 5 for v in draws(wide, d, 500)), d.type
    fractional = spec(type="integer", min=1.4, max=3.4)  # only 2 and 3 are legal
    assert set(draws(fractional, dist(type="normal", mean=0, stddev=5), 500)) <= {2, 3}


def test_weighted_option_outside_the_enum_is_an_error():
    """A weight for a value the field does not allow is reported, not generated."""
    with pytest.raises(ValueError, match="allowed values"):
        draws(spec(type="category", enum=["A", "B"]), dist(type="weighted", weights={"A": 1, "C": 1}), 200)


def test_distribution_range_that_misses_the_field_range_is_an_error():
    """A distribution whose range does not overlap the field's range is rejected with a message."""
    with pytest.raises(ValueError, match="does not overlap"):
        draws(spec(type="integer", min=1, max=5), dist(type="uniform", min=10, max=20), 5)
