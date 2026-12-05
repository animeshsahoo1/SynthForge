"""Which entity comes first, and how many rows each one has.

Row counts are exact and known before any row is made (``resolve_volumes``). A child that
hangs under a parent (fan-out or one-to-one) gets its count from its parent, one draw per
parent, so a child row can always be traced back to its parent index.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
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


def build_layout(schema: Schema, config: Config) -> Layout:
    check_config(schema, config)  # refuse a config that does not fit the schema, listing every problem
    layout = Layout()
    for name in dependency_order(schema):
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
