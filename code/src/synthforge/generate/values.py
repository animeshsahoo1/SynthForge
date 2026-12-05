"""Value generators: one random value for a field spec, from a seeded ``random.Random``.

Every value is in its native Python type (see MODULE1_PLAN.md 3.3) and obeys the spec's
limits. Words (names, companies, sentences) come from Faker, driven by our seeded stream so the
same seed always gives the same text.
"""

from __future__ import annotations

import math
import random
import re
import string
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from faker import Faker

from synthforge.model import FieldSpec

from .countries import CODES as COUNTRY_CODES, COUNTRIES
from .pattern import generate_from_pattern

_fake = Faker("en_US")

DEFAULT_DATE_MIN, DEFAULT_DATE_MAX = "2020-01-01", "2026-12-31"
DEFAULT_INT_MIN, DEFAULT_INT_MAX = 0, 10_000
DEFAULT_BOOL_BIAS = 0.9  # chance of the schema's `default` value for a boolean


def make_value(spec: FieldSpec, rng: random.Random, *, bounds: Optional[tuple[str, str]] = None) -> Any:
    """One random value for ``spec``. ``bounds`` narrows a date or timestamp range (ISO text)."""
    kind = spec.type
    if kind == "integer":
        return _integer(spec, rng)
    if kind == "decimal":
        return _decimal(spec, rng)
    if kind == "boolean":
        return _boolean(spec, rng)
    if kind == "string":
        return _string(spec, rng)
    if kind == "text":
        return _text(spec, rng)
    if kind == "category":
        return _category(spec, rng)
    if kind == "date":
        return _date(spec, rng, bounds)
    if kind == "timestamp":
        return _timestamp(spec, rng, bounds)
    if kind == "uuid":
        return str(uuid.UUID(int=rng.getrandbits(128), version=4))
    if kind == "email":
        return _email(rng)
    if kind == "url":
        return f"https://{_slug(rng)}.example.com"
    raise NotImplementedError(f"{kind!r} is a container: build it with GenerationContext, which also applies distributions")


def _integer(spec: FieldSpec, rng: random.Random) -> int:
    lo = DEFAULT_INT_MIN if spec.min is None else math.ceil(spec.min)
    hi = DEFAULT_INT_MAX if spec.max is None else math.floor(spec.max)
    if spec.enum:
        return rng.choice(spec.enum)
    return rng.randint(lo, hi)


def _decimal(spec: FieldSpec, rng: random.Random) -> Decimal:
    scale = 2 if spec.scale is None else spec.scale
    unit = Decimal(10) ** -scale
    lo = Decimal(str(0 if spec.min is None else spec.min))
    hi = Decimal(str(DEFAULT_INT_MAX if spec.max is None else spec.max))
    # draw whole units (cents for scale 2): exact, and inside [min, max] after rounding
    lo_n = int((lo / unit).to_integral_value(rounding="ROUND_CEILING"))
    hi_n = int((hi / unit).to_integral_value(rounding="ROUND_FLOOR"))
    return (Decimal(rng.randint(lo_n, hi_n)) * unit).quantize(unit, rounding=ROUND_HALF_UP)


def _boolean(spec: FieldSpec, rng: random.Random) -> bool:
    if isinstance(spec.default, bool):
        return spec.default if rng.random() < DEFAULT_BOOL_BIAS else not spec.default
    return rng.random() < 0.5


def _category(spec: FieldSpec, rng: random.Random) -> Any:
    if not spec.enum:
        raise ValueError("category field needs an enum")
    return rng.choice(spec.enum)


def _fits(value: str, spec: FieldSpec) -> bool:
    if spec.min_length is not None and len(value) < spec.min_length:
        return False
    if spec.max_length is not None and len(value) > spec.max_length:
        return False
    return spec.pattern is None or re.fullmatch(spec.pattern, value) is not None


def _semantic_string(semantic: Optional[str], rng: random.Random) -> Optional[str]:
    _fake.random = rng
    if semantic == "person.full_name":
        return f"{_fake.first_name()} {_fake.last_name()}"
    if semantic == "person.first_name":
        return _fake.first_name()
    if semantic == "person.last_name":
        return _fake.last_name()
    if semantic == "company.name":
        return _fake.company()
    if semantic == "text.title":  # a short title such as "Quiet Harbor Season"
        return _fake.sentence(nb_words=3).rstrip(".").title()
    if semantic == "product.name":
        return f"{_fake.word().title()} {_fake.word().title()}"
    if semantic in ("country.code", "country.alpha2"):  # any ISO 3166-1 alpha-2 code
        return rng.choice(COUNTRY_CODES)
    if semantic == "country.name":
        return rng.choice(COUNTRIES)[1]
    return None


def _string(spec: FieldSpec, rng: random.Random) -> str:
    candidate = _semantic_string(spec.semantic_type, rng)
    if candidate is not None and _fits(candidate, spec):
        return candidate
    if spec.pattern:
        for _ in range(20):  # a pattern with a length limit may need a retry
            candidate = generate_from_pattern(spec.pattern, rng)
            if _fits(candidate, spec):
                return candidate
        raise ValueError(f"no value of pattern {spec.pattern!r} fits the length limits")
    lo = max(spec.min_length or 1, 1)
    hi = spec.max_length if spec.max_length is not None else max(lo, 12)
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(lo, hi)))


def _text(spec: FieldSpec, rng: random.Random) -> str:
    """Faker sentences, at least ``min_length`` and at most ``max_length`` characters."""
    _fake.random = rng
    limit = spec.max_length if spec.max_length is not None else 200
    floor = spec.min_length or 0
    text = _fake.text(max_nb_chars=max(limit, 5))
    while len(text) < floor:  # a long minimum: add more sentences
        text += " " + _fake.sentence()
    text = text[:limit].rstrip()
    return text.ljust(floor, "a")  # only reached when truncation cut below the minimum


def _slug(rng: random.Random) -> str:
    _fake.random = rng
    return f"{_fake.domain_word()}-{rng.randint(1, 9999)}"


def _email(rng: random.Random) -> str:
    """first.last.n@example.test: the number keeps addresses distinct, the domain is reserved."""
    _fake.random = rng
    first = re.sub(r"[^a-z]", "", _fake.first_name().lower())
    last = re.sub(r"[^a-z]", "", _fake.last_name().lower())
    return f"{first}.{last}.{rng.randint(1, 99999)}@example.test"


def _date_bounds(spec: FieldSpec, bounds: Optional[tuple[str, str]]) -> tuple[date, date]:
    """Schema min/max, narrowed by the config's date range."""
    lo = str(spec.min or DEFAULT_DATE_MIN)[:10]
    hi = str(spec.max or DEFAULT_DATE_MAX)[:10]
    if bounds:
        lo, hi = max(lo, bounds[0][:10]), min(hi, bounds[1][:10])
    if lo > hi:
        raise ValueError(f"date range is empty: {lo} to {hi}")
    return date.fromisoformat(lo), date.fromisoformat(hi)


def _date(spec: FieldSpec, rng: random.Random, bounds: Optional[tuple[str, str]]) -> date:
    lo, hi = _date_bounds(spec, bounds)
    return lo + timedelta(days=rng.randint(0, (hi - lo).days))


def _timestamp(spec: FieldSpec, rng: random.Random, bounds: Optional[tuple[str, str]]) -> datetime:
    lo, hi = _date_bounds(spec, bounds)
    start = datetime(lo.year, lo.month, lo.day, tzinfo=timezone.utc)
    end = datetime(hi.year, hi.month, hi.day, 23, 59, 59, tzinfo=timezone.utc)
    return start + timedelta(seconds=rng.randint(0, int((end - start).total_seconds())))
