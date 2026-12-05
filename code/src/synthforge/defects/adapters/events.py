# STAND-IN: replaced at merge by person 1 (event generator)
"""Clean events for a stream entity, from the pipeline section of a config.

Needed because P03 cannot be rebuilt from its files: the missing batch's events do not exist.
"""
import string
import uuid
from datetime import timedelta

from ..fields import format_temporal, parse_timestamp, quantize
from . import native
from .rng import stream as seeded

CITIES = ["Northbridge", "Port Ellis", "Westhaven", "Lakemont", "Ashford Vale", "Redcliff"]


def _value(f, rng, distribution):
    kind = (distribution or {}).get("type")
    if f.enum:
        weights = (distribution or {}).get("weights")
        return rng.choices(list(weights), list(weights.values()))[0] if weights else rng.choice(f.enum)
    if f.type == "uuid":
        return str(uuid.UUID(int=rng.getrandbits(128), version=4))
    if f.type in ("integer", "decimal"):
        low, high = f.min if f.min is not None else 0, f.max if f.max is not None else 100
        if kind == "normal":
            value = min(max(rng.gauss(distribution["mean"], distribution["stddev"]), low), high)
        else:
            value = rng.uniform(low, min(high, low + 100))
        return int(value) if f.type == "integer" else quantize(round(value, f.scale or 2), f)
    if f.type == "boolean":
        return rng.random() < 0.5
    if f.type == "array":
        counts = (distribution or {}).get("weights", {"0": 50, "1": 35, "2": 15})
        count = int(rng.choices(list(counts), list(counts.values()))[0])
        count = max(count, f.min_items or 0)
        return rng.sample(f.items.enum, count) if f.items and f.items.enum else ["item"] * count
    if f.type == "object":
        return {g.name: _value(g, rng, None) for g in f.fields}
    if f.pattern and f.pattern.startswith("^") and "-[0-9]{" in f.pattern:
        prefix, digits = f.pattern[1:].split("-[0-9]{")
        return f"{prefix}-" + "".join(rng.choice(string.digits) for _ in range(int(digits.split("}")[0])))
    if f.type == "email":
        return f"user{rng.randint(1, 10 ** 6)}@example.test"
    if f.type == "url":
        return f"https://example.com/{rng.randint(1, 10 ** 6)}"
    return rng.choice(CITIES)[: f.max_length or 40]


class EventFactory:
    def __init__(self, schema, config):
        self.entity = next(e for e in schema.entities if e.stream)
        self.version, self.config = schema.schema_version, config
        self.settings = config.raw["pipeline"]
        self.start = parse_timestamp(self.settings["start"])

    def event(self, batch: int, key) -> dict:
        meta, settings = self.entity.stream, self.settings
        distributions = self.config.raw.get("distributions", {})
        rng = seeded(self.config.seed, "generate", "event", batch, key)
        low, high = settings.get("events_minute_window", [0, settings["batch_minutes"] - 10])
        at = self.start + timedelta(minutes=batch * settings["batch_minutes"],
                                    seconds=rng.randint(low * 60, high * 60 - 1))
        delay = distributions.get("ingest_delay_seconds", {"min": 5, "max": 540})
        row = {}
        for f in self.entity.fields:
            if f.name == meta["event_time_field"]:
                row[f.name] = format_temporal(at, "timestamp")
            elif f.name == meta["ingest_time_field"]:
                row[f.name] = format_temporal(at + timedelta(seconds=rng.randint(delay["min"], delay["max"])),
                                              "timestamp")
            elif f.name == meta["checkpoint_field"]:
                row[f.name] = f"CP-{settings.get('checkpoint_start', 1) + batch:06d}"
            elif f.name == meta["schema_version_field"]:
                row[f.name] = self.version
            else:
                distribution = distributions.get("tags.count" if f.name == "tags" else f.name)
                row[f.name] = _value(f, rng, distribution)
        if native.NATIVE:
            row = native.native_row(row, self.entity, f"{self.entity.name}:{batch}.{key}", 0)
            row["_batch"] = batch
        return row

    def events(self) -> list:
        base = self.settings.get("events_per_batch", 40)
        rng = seeded(self.config.seed, "generate", "volume")
        return [self.event(batch, i) for batch in range(self.settings["batches"])
                for i in range(base + rng.randint(-base // 10, base // 10))]

    def extra(self, batch: int, i: int) -> dict:
        """A further clean event, for a volume spike."""
        return self.event(batch, f"extra-{i}")
