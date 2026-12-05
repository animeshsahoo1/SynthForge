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
from bisect import bisect_right
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from itertools import accumulate
from typing import Any, Mapping, Optional

from synthforge.model import Config, Entity, Schema
from synthforge.rng import stream as seeded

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


SIZE_SPREAD = 0.15  # a batch holds up to this share more or fewer events than the average


@lru_cache(maxsize=64)
def _sizes(seed: str, batches: int, per_batch: int) -> tuple:
    """Events in each batch: they vary around ``per_batch`` (a real stream is never exactly even), the total stays
    ``batches * per_batch`` and the same seed gives the same sizes."""
    spread = int(per_batch * SIZE_SPREAD)
    if spread == 0 or batches < 2:
        return (per_batch,) * batches
    rng = seeded(seed, "stream", "batch sizes")
    sizes = [per_batch + rng.randint(-spread, spread) for _ in range(batches)]
    short = batches * per_batch - sum(sizes)
    while short:  # bring the total back to batches * per_batch without leaving the allowed range
        i = rng.randrange(batches)
        step = 1 if short > 0 else -1
        if abs(sizes[i] + step - per_batch) <= spread:
            sizes[i] += step
            short -= step
    return tuple(sizes)


def batch_sizes(config: Config) -> tuple:
    s = settings(config)
    return _sizes(str(config.seed), int(s["batches"]), int(s.get("events_per_batch", 40)))


def locate(config: Config, index: int) -> tuple:
    """(batch, place in the batch, events in the batch) of the event with this index."""
    sizes = batch_sizes(config)
    ends = list(accumulate(sizes))
    batch = min(bisect_right(ends, index), len(sizes) - 1)
    return batch, index - (ends[batch - 1] if batch else 0), sizes[batch]


def batch_of(config: Config, index: int) -> int:
    return locate(config, index)[0]


def apply_timing(schema: Schema, config: Config, entity: Entity, row: dict, rng: random.Random, batch: int,
                 place: Optional[tuple] = None) -> None:
    """Place one event: its times, its checkpoint and its schema version.

    ``place`` is (position in the batch, events in the batch). The window of the batch is cut into that many equal
    slots and the event lands at random inside its own slot, so events are spread over the hour and a stream with a
    few events per batch has no long silences. Without it the event lands anywhere in the window.
    """
    s, meta = settings(config), entity.stream
    minutes = int(s["batch_minutes"])
    low, high = s.get("events_minute_window", [0, minutes - 10])
    start, end = int(low * 60), int(high * 60)
    if place and place[1] > 0:
        slot = (end - start) / place[1]
        first = start + int(slot * place[0])
        start, end = first, max(start + int(slot * (place[0] + 1)), first + 1)
    at = parse_start(s["start"]) + timedelta(minutes=batch * minutes, seconds=rng.randint(start, end - 1))
    delay = config.distributions.get("ingest_delay_seconds")
    lo, hi = (delay.min, delay.max) if delay is not None and delay.min is not None else DEFAULT_DELAY
    row[meta.event_time_field] = at
    row[meta.ingest_time_field] = at + timedelta(seconds=rng.randint(int(lo), int(hi)))
    row[meta.checkpoint_field] = f"CP-{int(s.get('checkpoint_start', 1)) + batch:06d}"
    row[meta.schema_version_field] = schema.schema_version
