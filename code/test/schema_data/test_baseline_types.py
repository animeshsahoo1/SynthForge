"""Baseline types and rules of the other cases: text, min_age, max_duration, web form and API schemas."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate, resolve_volumes
from synthforge.generate.conformance import check_rows
from synthforge.generate.values import make_value
from synthforge.model import Config, FieldSpec, Schema
from synthforge.rng import stream

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)
needs_samples = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")


def _load(pattern):
    return json.loads(next(PACKS.rglob(pattern)).read_text(encoding="utf-8"))


def generate_all(schema, cfg):
    ctx = GenerationContext(schema, cfg)
    return {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


# ---- text ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("spec", [
    {"type": "text", "max_length": 500},
    {"type": "text", "min_length": 300, "max_length": 500},
    {"type": "text", "max_length": 20},
    {"type": "text", "min_length": 5, "max_length": 5},   # edge: minimum equals maximum
    {"type": "text", "min_length": 50},                    # edge: only a minimum
])
def test_text_respects_min_and_max_length(spec):
    """Free text is made of sentences and always has a length inside the field's limits."""
    s = FieldSpec.model_validate(spec)
    rng = stream(1, "text")
    for _ in range(300):
        value = make_value(s, rng)
        assert isinstance(value, str) and value
        assert len(value) >= (s.min_length or 0) and len(value) <= (s.max_length or 10_000)


# ---- rules of the other cases ---------------------------------------------------------------------------

def _schema(rule, fields):
    return Schema.model_validate({"schema_id": "t", "schema_version": "1",
                                  "entities": [{"name": "e", "fields": fields}],
                                  "rules": [dict(rule_id="X1", entity="e", **rule)]})


def test_min_age_moves_a_too_young_date_of_birth():
    """min_age 16: a birth date under 16 years before the event is moved earlier; an old enough one is kept."""
    from synthforge.generate._derive import apply_rules
    schema = _schema({"type": "min_age", "field": "dob", "reference": "event", "years": 16},
                     [{"name": "dob", "type": "date", "min": "1940-01-01", "max": "2010-12-31"},
                      {"name": "event", "type": "date"}])
    entity, rng = schema.entities[0], stream(1, "age")
    young = {"dob": date(2010, 12, 31), "event": date(2026, 12, 1)}
    apply_rules(None, schema, entity, young, rng, 0)
    assert young["dob"] <= date(2010, 12, 1) and young["dob"] >= date(1940, 1, 1)
    old = {"dob": date(1980, 5, 5), "event": date(2026, 12, 1)}
    apply_rules(None, schema, entity, old, rng, 0)
    assert old["dob"] == date(1980, 5, 5)
    leap = {"dob": date(2008, 3, 1), "event": date(2024, 2, 29)}   # edge: the event falls on 29 February
    apply_rules(None, schema, entity, leap, rng, 0)
    assert leap["dob"] <= date(2008, 2, 29)


def test_max_duration_shortens_a_too_long_slot():
    """max_duration_minutes 240: an end 10 hours after the start is pulled back to at most 4 hours."""
    from synthforge.generate._derive import apply_rules
    stamp = {"type": "timestamp", "min": "2026-12-01", "max": "2026-12-31"}
    schema = _schema({"type": "max_duration_minutes", "start": "s", "end": "t", "value": 240},
                     [{"name": "s", **stamp}, {"name": "t", **stamp}])
    start = datetime(2026, 12, 5, 8, 0).astimezone()
    row = {"s": start, "t": start + timedelta(hours=10)}
    apply_rules(None, schema, schema.entities[0], row, stream(1, "dur"), 0)
    assert timedelta(0) < row["t"] - row["s"] <= timedelta(minutes=240)


# ---- the other cases' schemas generate clean data ----------------------------------------------------------

@needs_samples
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, "form", 20261206])
def test_web_form_schema_generates_clean_registrations(seed):
    """event_registration (nested arrays, conditional fields, min_age, compare) passes every check, any seed."""
    schema = Schema.model_validate(_load("event_registration.canonical.json"))
    data = _load("P05*/input/generation_config.json")
    data["seed"] = seed
    data["volume"] = {"registrations": 120}
    cfg = Config.model_validate(data)
    assert check_rows(schema, generate_all(schema, cfg), cfg, counts=resolve_volumes(schema, cfg)) == []


@needs_samples
@pytest.mark.parametrize("seed", [1, 2, 3, "appointments"])
def test_appointment_schema_generates_clean_requests(seed):
    """appointments (end after start, at most 240 minutes) passes every check."""
    schema = Schema.model_validate(_load("appointments.canonical.json"))
    cfg = Config.model_validate({"schema": {}, "seed": seed, "volume": {e.name: 100 for e in schema.entities}})
    data = generate_all(schema, cfg)
    assert check_rows(schema, data, cfg, counts=resolve_volumes(schema, cfg)) == []
    first = data[schema.entities[0].name]
    assert first and all(timedelta(0) < r["end_time"] - r["start_time"] <= timedelta(minutes=240) for r in first)
