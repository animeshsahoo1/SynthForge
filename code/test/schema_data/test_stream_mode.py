"""Pipeline mode in the generator: events placed on a timeline, and clear errors for configs that give no volume."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from synthforge.generate import ConfigError, extra_event, generate, resolve_volumes
from synthforge.generate.stream import batch_sizes, locate
from synthforge.generate.conformance import check_rows
from synthforge.model import Config, Schema

ROOT = Path(__file__).resolve().parents[3]
PACKS = next((p for p in [
    ROOT / "code" / "test" / "fixtures",
    ROOT / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
] if (p / "01_schemas").exists() or (p / "schemas").exists()), None)
pytestmark = pytest.mark.skipif(PACKS is None, reason="sample data not extracted")


def load(pattern):
    return json.loads(next(PACKS.rglob(pattern)).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema():
    return load("shipment_event.v1.canonical.json")


@pytest.fixture(scope="module")
def config():
    return load("P03*/input/generation_config.json")


@pytest.fixture(scope="module")
def events(schema, config):
    return list(generate(schema, config, "shipment_events"))


def test_the_stream_size_comes_from_the_pipeline_section(schema, config, events):
    """12 batches of 40 events: resolve_volumes says 480 and that is what is generated; no 'volume' is needed."""
    assert resolve_volumes(schema, config) == {"shipment_events": 480}
    assert len(events) == 480


def test_each_event_sits_in_its_batch_window_with_a_later_arrival(config, events):
    """event_time is inside the batch's minutes, ingest_time is 5 to 540 seconds later, and times are real UTC datetimes."""
    start = datetime(2026, 11, 24, tzinfo=timezone.utc)
    for index, e in enumerate(events):
        batch = locate(Config.model_validate(config), index)[0]
        begin = start + timedelta(minutes=60 * batch)
        assert isinstance(e["event_time"], datetime) and e["event_time"].utcoffset() == timedelta(0)
        assert begin <= e["event_time"] < begin + timedelta(minutes=50)
        assert timedelta(seconds=5) <= e["ingest_time"] - e["event_time"] <= timedelta(seconds=540)


def test_batch_sizes_vary_around_the_average_and_add_up(config):
    """Batches hold 34 to 46 events, not always 40; the total stays 12 x 40 and the same seed gives the same sizes."""
    sizes = batch_sizes(Config.model_validate(config))
    assert len(sizes) == 12 and sum(sizes) == 480 and len(set(sizes)) > 3
    assert all(34 <= n <= 46 for n in sizes)
    assert sizes == batch_sizes(Config.model_validate(config))


def test_events_are_spread_over_the_hour_even_with_few_per_batch(schema, config):
    """Each event has its own slice of the window, so a batch of 6 events has no pause over 30 minutes."""
    sparse = {**config, "pipeline": {**config["pipeline"], "events_per_batch": 6}}
    times = sorted(e["event_time"] for e in generate(schema, sparse, "shipment_events"))
    assert max(b - a for a, b in zip(times, times[1:])) <= timedelta(minutes=30)


def test_checkpoint_and_schema_version_follow_the_batch(schema, config, events):
    """One checkpoint id per batch counting from 101, and every event carries the schema's version."""
    sizes = batch_sizes(Config.model_validate(config))
    assert {e["checkpoint_id"] for e in events[:sizes[0]]} == {"CP-000101"}
    assert {e["checkpoint_id"] for e in events[-sizes[-1]:]} == {"CP-000112"}
    assert {e["schema_version"] for e in events} == {schema["schema_version"]}


def test_generated_events_pass_the_independent_check(schema, config, events):
    """Types, ranges, patterns, the array and the nested location, and ingest_time >= event_time all hold."""
    problems = check_rows(Schema.model_validate(schema), {"shipment_events": events}, Config.model_validate(config),
                          counts={"shipment_events": 480})
    assert problems == []


def test_same_config_same_events(schema, config, events):
    """Reproducible like every other entity."""
    assert list(generate(schema, config, "shipment_events")) == events


def test_extra_events_for_a_spike_are_new_and_in_their_batch(schema, config, events):
    """Spike events belong to the asked batch (same window) and never repeat an existing event id."""
    extras = [extra_event(schema, config, "shipment_events", 3, i) for i in range(5)]
    begin = datetime(2026, 11, 24, 3, tzinfo=timezone.utc)
    ids = {e["event_id"] for e in events}
    for e in extras:
        assert begin <= e["event_time"] < begin + timedelta(minutes=50) and e["checkpoint_id"] == "CP-000104"
        assert e["event_id"] not in ids
    assert len({e["event_id"] for e in extras}) == 5


def test_a_config_with_no_volume_says_where_the_size_is_set(schema):
    """An API config has no 'volume'; the error names the planner function that sets it up, not just 'no volume'."""
    appointments = load("appointments.canonical.json")
    with pytest.raises(ConfigError, match="make_api_plan"):
        resolve_volumes(appointments, load("P04*/input/generation_config.json"))
    no_section = dict(load("P03*/input/generation_config.json"))
    del no_section["pipeline"]
    with pytest.raises(ValueError, match="pipeline"):
        resolve_volumes(schema, no_section)
