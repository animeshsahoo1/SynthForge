"""Distributions: shape how a field's values are spread (weighted, normal, skewed, ...).

``generate_value`` is the single entry point for a field. With no distribution it falls
back to the uniform generators in ``values.py``. ``optional_parent`` is about keys, not
values, so it is handled with the relationships (``relations.py``), not here.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from synthforge.model import Distribution, FieldSpec

from .values import make_value

_REDRAWS = 50  # tries to land a normal draw inside [min, max] before clamping


def generate_value(
    spec: FieldSpec,
    rng: random.Random,
    dist: Optional[Distribution] = None,
    *,
    index: int = 0,
    bounds: Optional[tuple[str, str]] = None,
) -> Any:
    """One value for ``spec`` shaped by ``dist``. ``index`` is the 0-based row index (sequential)."""
    if dist is None:
        return make_value(spec, rng, bounds=bounds)
    kind = dist.type
    if kind == "weighted":
        return _weighted(spec, dist, rng)
    if kind == "normal":
        return _normal(spec, dist, rng)
    if kind == "sequential":
        return _sequential(spec, dist, index)
    if kind == "skewed":
        return _skewed(spec, dist, rng)
    if kind == "uniform":
        return _uniform(spec, dist, rng, bounds)
    raise ValueError(f"distribution {kind!r} is not a value distribution (see relations.py)")


def _cast(spec: FieldSpec, number: float | int | Decimal) -> Any:
    """Turn a drawn number into the field's own type, always inside the field's min and max."""
    if spec.type == "integer":
        lo = None if spec.min is None else math.ceil(spec.min)
        hi = None if spec.max is None else math.floor(spec.max)
        value = int(round(number))
        value = value if lo is None else max(value, lo)
        return value if hi is None else min(value, hi)
    scale = 2 if spec.scale is None else spec.scale
    unit = Decimal(10) ** -scale
    value = Decimal(str(number)).quantize(unit, rounding=ROUND_HALF_UP)
    if spec.min is not None:
        value = max(value, Decimal(str(spec.min)).quantize(unit, rounding="ROUND_CEILING"))
    if spec.max is not None:
        value = min(value, Decimal(str(spec.max)).quantize(unit, rounding="ROUND_FLOOR"))
    return value


def _from_key(spec: FieldSpec, key: str) -> Any:
    """Weights are keyed by text; give back the value in the field's type."""
    if spec.enum:
        for option in spec.enum:
            if str(option) == key:
                return option
    if spec.type == "integer":
        return int(key)
    if spec.type == "decimal":
        return Decimal(key)
    if spec.type == "boolean":
        return key.lower() in ("true", "1", "yes")
    return key


def _weighted(spec: FieldSpec, dist: Distribution, rng: random.Random) -> Any:
    keys = list(dist.weights)  # dict keeps insertion order, so this is stable
    key = rng.choices(keys, weights=[dist.weights[k] for k in keys])[0]
    if key == "" and not spec.required and not (spec.enum and "" in spec.enum):
        return None  # a blank option leaves the optional field empty
    value = _from_key(spec, key)
    if spec.enum and value not in spec.enum:
        raise ValueError(f"weighted option {key!r} is not one of the field's allowed values {spec.enum}")
    if spec.type in ("integer", "decimal") and ((spec.min is not None and value < spec.min)
                                                or (spec.max is not None and value > spec.max)):
        raise ValueError(f"weighted option {key!r} is outside the field's range [{spec.min}, {spec.max}]")
    return value


def _limits(spec: FieldSpec, dist: Distribution) -> tuple[float, float]:
    """Overlap of the distribution's range and the field's own range."""
    lows = [float(b) for b in (dist.min, spec.min) if b is not None]
    highs = [float(b) for b in (dist.max, spec.max) if b is not None]
    lo, hi = max(lows, default=float("-inf")), min(highs, default=float("inf"))
    if lo > hi:
        raise ValueError(f"distribution range [{dist.min}, {dist.max}] does not overlap the field's [{spec.min}, {spec.max}]")
    return lo, hi


def _normal(spec: FieldSpec, dist: Distribution, rng: random.Random) -> Any:
    lo, hi = _limits(spec, dist)
    for _ in range(_REDRAWS):
        x = rng.gauss(dist.mean, dist.stddev)
        if lo <= x <= hi:
            break
    else:  # a very narrow range: clamp instead of looping forever
        x = min(max(x, lo), hi)
    return _cast(spec, x)


def _sequential(spec: FieldSpec, dist: Distribution, index: int) -> Any:
    step = 1 if dist.step is None else dist.step
    if isinstance(dist.start, str):
        raise ValueError("sequential 'start' must be a number")
    return _cast(spec, dist.start + index * step)


def _skewed(spec: FieldSpec, dist: Distribution, rng: random.Random) -> Any:
    """Small values most likely: the weight of the k-th value is ``decay ** k``."""
    lo, hi = _limits(spec, dist)
    values = list(range(math.ceil(lo), math.floor(hi) + 1))
    if not values:
        raise ValueError(f"skewed range [{dist.min}, {dist.max}] holds no whole number inside the field's limits")
    weights = [dist.decay**k for k in range(len(values))]
    return _cast(spec, rng.choices(values, weights=weights)[0])


def _parse_utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def _uniform(spec: FieldSpec, dist: Distribution, rng: random.Random,
             bounds: Optional[tuple[str, str]]) -> Any:
    if spec.type == "timestamp" and isinstance(dist.start, str) and dist.end:
        start, end = _parse_utc(dist.start), _parse_utc(dist.end)
        step = timedelta(minutes=dist.step_minutes or 1)
        return start + step * rng.randint(0, int((end - start) / step))
    lows = [b for b in (dist.min, spec.min) if b is not None]
    highs = [b for b in (dist.max, spec.max) if b is not None]
    narrowed = spec.model_copy(update={  # never wider than the field's own range
        "min": max(lows) if lows else None,
        "max": min(highs) if highs else None,
    })
    if narrowed.min is not None and narrowed.max is not None and narrowed.min > narrowed.max:
        raise ValueError(f"distribution range [{dist.min}, {dist.max}] does not overlap the field's [{spec.min}, {spec.max}]")
    return make_value(narrowed, rng, bounds=bounds)
