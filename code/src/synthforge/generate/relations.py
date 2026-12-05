"""Which entity comes first, and how many rows each one has.

Row counts are exact and known before any row is made (``resolve_volumes``). A child that
hangs under a parent (fan-out or one-to-one) gets its count from its parent, one draw per
parent, so a child row can always be traced back to its parent index.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, timedelta
from graphlib import CycleError, TopologicalSorter
from itertools import accumulate

from synthforge.model import ChildVolume, Config, Relationship, Schema
from synthforge.rng import stream

from . import stream as stream_mode
from .check import ConfigError, check_config


def dependency_order(schema: Schema) -> list[str]:
    """Entity names, parents before children. A cycle or self-reference is an error."""
    graph: dict[str, set[str]] = {e.name: set() for e in schema.entities}
    for rel in schema.relationships:
        if rel.parent == rel.child:
            raise ValueError(f"{rel.relationship_id}: {rel.parent} references itself (not supported)")
        graph[rel.child].add(rel.parent)
    try:
        return list(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError(f"relationships form a cycle: {' -> '.join(exc.args[1])}") from exc


@dataclass
class Layout:
    """Row counts, plus the parent-to-child ranges of entities that hang under a parent."""

    counts: dict[str, int] = field(default_factory=dict)
    via: dict[str, Relationship] = field(default_factory=dict)       # child entity -> its parent relationship
    ends: dict[str, list[int]] = field(default_factory=dict)         # child entity -> cumulative end per parent
    period: dict[str, "PeriodPlan"] = field(default_factory=dict)    # period-seeded entity -> its days

    def parent_of(self, child: str, index: int) -> tuple[int, int]:
        """(parent index, 1-based position within that parent) of a child row."""
        ends = self.ends[child]
        parent = bisect_right(ends, index)
        start = ends[parent - 1] if parent else 0
        return parent, index - start + 1

    def children_of(self, child: str, parent_index: int) -> range:
        """Child row indexes that belong to one parent."""
        ends = self.ends[child]
        return range(ends[parent_index - 1] if parent_index else 0, ends[parent_index])


@dataclass
class PeriodPlan:
    """Rows of a period-seeded entity, day by day. Day ``d`` has ``per_day[d]`` rows; row k of a day depends
    only on (seed, entity, day, k), so November alone equals November inside a full-year run."""

    field: str
    days: list[date]
    ends: list[int]

    def locate(self, index: int) -> tuple[date, int]:
        i = bisect_right(self.ends, index)
        start = self.ends[i - 1] if i else 0
        return self.days[i], index - start


def _period_settings(config: Config) -> dict:
    raw = (config.model_extra or {}).get("period_seeding")
    if raw is None:
        return {}
    items = raw if isinstance(raw, list) else [raw]
    out, problems = {}, []
    for n, item in enumerate(items):
        where = f"period_seeding[{n}]" if isinstance(raw, list) else "period_seeding"
        if not isinstance(item, dict) or not isinstance(item.get("field"), str) or "." not in item["field"]:
            problems.append(f"{where}: needs field as 'entity.field'")
            continue
        entity, fname = item["field"].split(".", 1)
        start, end = item.get("start"), item.get("end")
        dr = config.date_range
        if (start is None or end is None) and dr is not None and dr.field == item["field"]:
            start, end = start or dr.start, end or dr.end
        try:
            first, last = date.fromisoformat(str(start)[:10]), date.fromisoformat(str(end)[:10])
        except ValueError:
            problems.append(f"{where}: start and end must be ISO dates (or come from a matching date_range)")
            continue
        if first > last:
            problems.append(f"{where}: start {first} is after end {last}")
            continue
        per_day = item.get("per_day")
        if isinstance(per_day, bool) or not (
                (isinstance(per_day, int) and per_day >= 0)
                or (isinstance(per_day, dict) and isinstance(per_day.get("min"), int)
                    and isinstance(per_day.get("max"), int) and 0 <= per_day["min"] <= per_day["max"])):
            problems.append(f"{where}: per_day must be a whole number >= 0 or {{min, max}} with 0 <= min <= max")
            continue
        out[entity] = (fname, first, last, per_day)
    if problems:
        raise ConfigError(problems)
    return out


def build_layout(schema: Schema, config: Config) -> Layout:
    periods = _period_settings(config)  # first: a bad period setting explains a missing volume
    layout = Layout()
    for name in periods:
        if name not in {e.name for e in schema.entities}:
            raise ConfigError([f"period_seeding: no such entity {name!r}"])
        fname = periods[name][0]
        spec = next((f for f in schema.entity(name).fields if f.name == fname), None)
        if spec is None or spec.type not in ("date", "timestamp"):
            raise ConfigError([f"period_seeding: {name}.{fname} must be a date or timestamp field"])
        if name in config.volume:
            raise ConfigError([f"volume.{name}: {name} is period seeded, so its size comes from period_seeding.per_day; "
                               f"remove its volume"])
    check_config(schema, config)  # refuse a config that does not fit the schema, listing every problem
    for name in dependency_order(schema):
        if name in periods:
            fname, first, last, per_day = periods[name]
            days, ends, total = [], [], 0
            d = first
            while d <= last:
                n = per_day if isinstance(per_day, int) else \
                    stream(config.seed, name, "per_day", d.isoformat()).randint(per_day["min"], per_day["max"])
                total += n
                days.append(d)
                ends.append(total)
                d += timedelta(days=1)
            layout.period[name] = PeriodPlan(fname, days, ends)
            layout.counts[name] = total
            continue
        if config.mode == "pipeline" and schema.entity(name).stream:  # a stream's size comes from its pipeline section
            layout.counts[name] = stream_mode.event_count(config)
            continue
        volume = config.volume.get(name)
        if volume is None:
            hint = "" if config.mode == "dataset" else (
                f" ({config.mode} configs give their size in the '{config.mode}' section; the planner's "
                f"make_{config.mode}_plan sets it up)")
            raise ConfigError([f"volume.{name}: no volume given for entity {name!r}{hint}"])
        if not isinstance(volume, ChildVolume):
            layout.counts[name] = volume
            _spread_under_parent(schema, config, layout, name)
            continue
        rel = schema.relationship(volume.relationship)
        if rel.child != name:
            raise ValueError(f"volume of {name!r} uses {rel.relationship_id}, which is for {rel.child!r}")
        per_parent = []
        for p in range(layout.counts[rel.parent]):
            rng = stream(config.seed, rel.relationship_id, p)
            if volume.per_parent is not None:
                per_parent.append(rng.randint(volume.per_parent.min, volume.per_parent.max))
            else:
                per_parent.append(int(rng.random() < volume.per_parent_probability))
        layout.via[name] = rel
        layout.ends[name] = list(accumulate(per_parent))
        layout.counts[name] = layout.ends[name][-1] if per_parent else 0
    return layout


def _spread_under_parent(schema: Schema, config: Config, layout: Layout, name: str) -> None:
    """A child with a plain row count that a parent adds up (``derived_sum``) must still know its parent's lines.

    The rows are shared out over the parents with one draw per row, so the count stays exactly as asked and the same
    seed gives the same split.
    """
    for rule in schema.rules:
        if getattr(rule, "type", None) != "derived_sum":
            continue
        rel = schema.relationship(rule.relationship)
        if rel.child != name or name in layout.via:
            continue
        parents = layout.counts.get(rel.parent, 0)
        if parents < 1:
            raise ConfigError([f"volume.{rel.parent}: {rel.parent} needs at least one row to hold the {name} that {rule.rule_id} adds up"])
        rng = stream(config.seed, rel.relationship_id, "spread")
        per_parent = [0] * parents
        for _ in range(layout.counts[name]):
            per_parent[rng.randrange(parents)] += 1
        layout.via[name] = rel
        layout.ends[name] = list(accumulate(per_parent))
        return


def resolve_volumes(schema: Schema, config: Config) -> dict[str, int]:
    """Exact row count per entity, equal to what ``generate`` yields."""
    return dict(build_layout(schema, config).counts)
