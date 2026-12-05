"""Stand-ins for other modules' stage functions, so the runner works before they land.

Deterministic (SHA-256 seeding, no global random). Replace via runner.Stages(...).
"""

from __future__ import annotations

import hashlib
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Iterable, Mapping


def _rng(*parts: Any) -> random.Random:
    digest = hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def entity_volume(config: Mapping[str, Any], name: str, default: int = 10) -> int:
    v = (config.get("volume") or {}).get(name, default)
    return v if isinstance(v, int) else default


def _value(f: Mapping[str, Any], rng: random.Random, i: int) -> Any:
    t = f.get("type", "string")
    if f.get("enum"):
        return rng.choice(f["enum"])
    if t == "integer":
        return rng.randint(int(f.get("min", 0)), int(f.get("max", 1000)))
    if t == "decimal":
        scale = int(f.get("scale", 2))
        lo, hi = float(f.get("min", 0)), float(f.get("max", 1000))
        return Decimal(str(round(rng.uniform(lo, hi), scale))).quantize(Decimal(1).scaleb(-scale))
    if t == "boolean":
        return rng.random() < 0.5
    if t == "date":
        return date(2026, 1, 1) + timedelta(days=rng.randint(0, 330))
    if t == "timestamp":
        return datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=rng.randint(0, 28_000_000))
    if t == "uuid":
        import uuid
        return str(uuid.UUID(int=rng.getrandbits(128), version=4))
    if t == "email":
        return f"user{i}@example.test"
    if t == "url":
        return f"https://example.com/{i}"
    if t == "object":
        return {sf["name"]: _value(sf, rng, i) for sf in f.get("fields", [])}
    if t == "array":
        item = dict(f.get("items") or {"type": "string"}, name="item")
        return [_value(item, rng, i) for _ in range(rng.randint(0, 3))]
    return f"{f.get('name', 'v')}-{i}"


def generate_chunk(schema: Mapping[str, Any], config: Mapping[str, Any], entity_name: str,
                   start: int, stop: int) -> Iterable[dict]:
    """Rows number start..stop-1. Each row is seeded by its own number, so any split gives the same rows."""
    entity = next(e for e in schema["entities"] if e["name"] == entity_name)
    seed = config.get("seed", 0)
    for i in range(start, stop):
        row: dict[str, Any] = {"_row_id": i, "_position": i + 1}
        for f in entity.get("fields", []):
            row[f["name"]] = _value(f, _rng(seed, entity_name, i, f["name"]), i)
        yield row


def volume(schema: Mapping[str, Any], config: Mapping[str, Any], entity_name: str) -> int:
    return entity_volume(config, entity_name)


def generate(schema: Mapping[str, Any], config: Mapping[str, Any], entity_name: str) -> Iterable[dict]:
    return generate_chunk(schema, config, entity_name, 0, entity_volume(config, entity_name))


def make_plan(schema: Mapping[str, Any], config: Mapping[str, Any]) -> dict:
    return {"applied_rules": []}


def inject(schema, config, plan, entity_name, rows):
    return rows, []
