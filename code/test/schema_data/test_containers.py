"""Arrays and nested objects (requirement 3), on the organisers' pipeline and web-form schemas."""

import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from synthforge.generate import GenerationContext, generate, resolve_volumes
from synthforge.generate.check import ConfigError, check_config
from synthforge.generate.conformance import check_rows
from synthforge.model import Config, Schema

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)
pytestmark = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")


def _load(pattern):
    return json.loads(next(PACKS.rglob(pattern)).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def events():
    return Schema.model_validate(_load("shipment_event.v1.canonical.json"))


@pytest.fixture(scope="module")
def form():
    return Schema.model_validate(_load("event_registration.canonical.json"))


def events_config(rows=600, **dist_changes):
    """P03's distributions as a plain dataset run (P03 itself is a pipeline-mode config)."""
    data = _load("P03*/input/generation_config.json")
    data.pop("pipeline", None)
    data.update(mode="dataset", volume={"shipment_events": rows})
    data["distributions"].pop("ingest_delay_seconds")  # a pipeline-mode setting, not a schema field
    data["distributions"].update(dist_changes)
    return Config.model_validate(data)


def generate_all(schema, cfg):
    ctx = GenerationContext(schema, cfg)
    return {e.name: list(generate(schema, cfg, e.name, ctx)) for e in schema.entities}


def test_event_data_with_object_and_array_passes_every_check(events):
    """Nested location and tags arrays are generated, and the whole dataset is exactly right."""
    cfg = events_config()
    check_config(events, cfg)
    data = generate_all(events, cfg)
    assert check_rows(events, data, cfg, counts=resolve_volumes(events, cfg)) == []


def test_nested_object_has_every_subfield_in_range(events):
    """location has city, country_code, lat and lon, with 4 decimals and in geographic range."""
    row = generate_all(events, events_config(50))["shipment_events"][0]
    assert set(row["location"]) == {"city", "country_code", "lat", "lon"}
    assert -90 <= row["location"]["lat"] <= 90 and row["location"]["lat"].as_tuple().exponent == -4


def test_array_length_follows_the_count_distribution(events):
    """tags.count weights 50/35/15 for 0, 1, 2 tags decide the array lengths."""
    rows = generate_all(events, events_config(1500))["shipment_events"]
    share = {n: c / len(rows) for n, c in Counter(len(r["tags"]) for r in rows if r["tags"] is not None).items()}
    assert set(share) <= {0, 1, 2}
    assert all(abs(share[n] - w) < 0.05 for n, w in {0: 0.5, 1: 0.35, 2: 0.15}.items())


def test_tags_are_distinct_labels_from_the_enum(events):
    """A shipment is never tagged with the same label twice."""
    for row in generate_all(events, events_config(300))["shipment_events"]:
        assert len(row["tags"]) == len(set(row["tags"]))
        assert set(row["tags"]) <= {"FRAGILE", "PRIORITY", "RETURN", "OVERSIZE"}


def test_default_array_length_without_a_distribution(events):
    """With no tags.count distribution the length is between min_items and max_items (0 to 4)."""
    cfg = events_config(400)
    del cfg.distributions["tags.count"]
    lengths = {len(r["tags"]) for r in generate_all(events, cfg)["shipment_events"]}
    assert lengths <= {0, 1, 2, 3, 4} and len(lengths) > 2


def test_registration_form_data_passes_every_check(form):
    """P05 (arrays of 1 to 3 sessions, blank-able options, min_age rule): fully clean."""
    cfg = Config.model_validate(_load("P05*/input/generation_config.json"))
    data = generate_all(form, cfg)
    assert check_rows(form, data, cfg, counts=resolve_volumes(form, cfg)) == []
    assert all(1 <= len(r["sessions"]) <= 3 for r in data["registrations"])


# ---- input checks around containers -------------------------------------------------------------------------

def test_count_distribution_must_stay_inside_the_array_limits(events):
    """tags.count with a weight for 9 tags (max is 4) is refused; so is tags.count on a field that is no array."""
    with pytest.raises(ConfigError, match="outside the field's range"):
        check_config(events, events_config(10, **{"tags.count": {"type": "weighted", "weights": {"1": 1, "9": 1}}}))
    with pytest.raises(ConfigError, match="no such field"):
        check_config(events, events_config(10, **{"weight_kg.count": {"type": "uniform", "min": 0, "max": 1}}))


def test_distribution_on_a_whole_container_is_refused(events):
    """A distribution cannot be put on location or tags themselves, only on what is inside."""
    with pytest.raises(ConfigError, match="cannot have a distribution"):
        check_config(events, events_config(10, tags={"type": "weighted", "weights": {"A": 1}}))


# ---- the checker notices container faults -------------------------------------------------------------------

FAULTS = [
    ("too many tags", lambda r: r.update(tags=["FRAGILE", "PRIORITY", "RETURN", "OVERSIZE", "FRAGILE"]), "over 4"),
    ("tag not in enum", lambda r: r.update(tags=["BROKEN"]), "is not in"),
    ("tags not a list", lambda r: r.update(tags="FRAGILE"), "not a valid array"),
    ("location missing key", lambda r: r["location"].pop("lat"), "keys differ"),
    ("location extra key", lambda r: r["location"].update(zip="1"), "keys differ"),
    ("latitude out of range", lambda r: r["location"].update(lat=r["location"]["lat"] * 0 + 95), "over the maximum"),
    ("city breaks pattern", lambda r: r["location"].update(city="C1ty"), "does not match"),
    ("location is not an object", lambda r: r.update(location=[1]), "not a valid object"),
]


@pytest.mark.parametrize("name,fault,expected", FAULTS, ids=[f[0] for f in FAULTS])
def test_checker_notices_container_faults(events, name, fault, expected):
    """Break one thing inside an array or object; the check must report it."""
    cfg = events_config(30)
    data = copy.deepcopy(generate_all(events, cfg))
    fault(data["shipment_events"][0])
    problems = check_rows(events, data, cfg)
    assert any(expected in p for p in problems), (name, problems[:3])
