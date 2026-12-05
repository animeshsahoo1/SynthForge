"""Pipeline mode: clean events placed on a timeline.

A stream config (``pipeline`` section) says: start, number of hourly batches, events per batch, the minutes of each batch
in which events happen, the delay between an event and its arrival, and the first checkpoint number. Each event gets:

* ``event_time``      inside its batch window
* ``ingest_time``     event time plus a delay (``ingest_delay_seconds`` distribution, default 5 to 540 seconds)
* the checkpoint id   one per batch
* the schema version  of the schema

Times are real UTC ``datetime`` values, like every other timestamp this module generates. The other fields come from the
normal generator, so patterns, ranges, arrays and nested objects work as in any entity.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from synthforge.model import Config, Entity, Schema

DEFAULT_DELAY = (5, 540)  # seconds between an event and its arrival


def stream_entity(schema: Schema) -> Entity:
    entity = next((e for e in schema.entities if e.stream), None)
    if entity is None:
        raise ValueError("pipeline mode needs an entity with stream metadata")
    return entity


def settings(config: Config) -> Mapping[str, Any]:
    if config.mode == "pipeline" and not config.pipeline:
        raise ValueError("a pipeline config needs a 'pipeline' section")
    return config.pipeline or {}


def event_count(config: Config) -> int:
    """Events in the whole stream: batches times events per batch."""
    s = settings(config)
    return int(s["batches"]) * int(s.get("events_per_batch", 40))


def parse_start(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def batch_of(config: Config, index: int) -> int:
    s = settings(config)
    return min(index // int(s.get("events_per_batch", 40)), int(s["batches"]) - 1)


def apply_timing(schema: Schema, config: Config, entity: Entity, row: dict, rng: random.Random, batch: int) -> None:
    """Place one event: its times, its checkpoint and its schema version."""
    s, meta = settings(config), entity.stream
    minutes = int(s["batch_minutes"])
    low, high = s.get("events_minute_window", [0, minutes - 10])
    at = parse_start(s["start"]) + timedelta(minutes=batch * minutes, seconds=rng.randint(int(low * 60), int(high * 60) - 1))
    delay = config.distributions.get("ingest_delay_seconds")
    lo, hi = (delay.min, delay.max) if delay is not None and delay.min is not None else DEFAULT_DELAY
    row[meta.event_time_field] = at
    row[meta.ingest_time_field] = at + timedelta(seconds=rng.randint(int(lo), int(hi)))
    row[meta.checkpoint_field] = f"CP-{int(s.get('checkpoint_start', 1)) + batch:06d}"
    row[meta.schema_version_field] = schema.schema_version
