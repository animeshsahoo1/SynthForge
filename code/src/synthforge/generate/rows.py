"""Build rows: field values, keys and foreign keys.

A row is a pure function of (seed, entity, row index), so any row can be rebuilt on its own.
Each row has its own stream ``stream(seed, entity, index)``; fields are drawn in schema order.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

from synthforge.model import Config, Distribution, Entity, Field, FieldSpec, Relationship, Schema
from synthforge.rng import stream

from ._derive import apply_rules
from . import stream as stream_mode
from .distributions import generate_value
from .relations import Layout, build_layout

_MAX_REDRAWS = 200  # tries to find an unused value for a unique field


class GenerationContext:
    """Per-run state: row counts, the key pool of every parent entity, used unique values.

    Create one per run and share it between ``generate`` calls. A parent entity is built on
    demand the first time a child needs its keys, so the call order does not matter.
    """

    def __init__(self, schema: Schema, config: Config):
        self.schema = schema
        self.config = config
        self.layout: Layout = build_layout(schema, config)
        # (entity, key columns) -> key tuple of every row, in row order
        self._pools: dict[tuple[str, tuple[str, ...]], list[tuple]] = {}
        # key column sets of each entity that some child points at
        self._referenced: dict[str, set[tuple[str, ...]]] = {e.name: set() for e in schema.entities}
        for rel in schema.relationships:
            self._referenced[rel.parent].add(tuple(rel.parent_key))
        self.null_rate = config.null_rate  # sparse profile: share of optional fields left empty
        self._rule_fields = {e.name: _fields_used_by_rules(schema, e.name) for e in schema.entities}

    # ---- keys -------------------------------------------------------------------------
    def keys(self, entity: str, columns: list[str]) -> list[tuple]:
        """Key tuples of every row of ``entity`` (built on first use)."""
        cols = tuple(columns)
        if (entity, cols) not in self._pools:
            for _ in self.rows(entity):
                pass
        return self._pools[(entity, cols)]

    # ---- rows -------------------------------------------------------------------------
    def rows(self, entity_name: str) -> Iterator[dict[str, Any]]:
        """All rows of one entity, in position order."""
        entity = self.schema.entity(entity_name)
        pools = {cols: [] for cols in self._referenced[entity_name]}
        used: dict[str, set] = {}
        rel = self.layout.via.get(entity_name)
        index = 0
        if rel is None:
            for index in range(self.layout.counts[entity_name]):
                yield self._record(entity, self.build_row(entity, index, used), pools)
        else:
            parents = self.keys(rel.parent, rel.parent_key)
            for parent_index, parent_key in enumerate(parents):
                for index in self.layout.children_of(entity_name, parent_index):
                    row = self.build_row(entity, index, used, parent_index=parent_index, parent_key=parent_key)
                    yield self._record(entity, row, pools)
        for cols, keys in pools.items():  # published only when the entity is complete
            self._pools[(entity_name, cols)] = keys

    def _record(self, entity: Entity, row: dict, pools: dict) -> dict:
        for cols, keys in pools.items():
            keys.append(tuple(row[c] for c in cols))
        return row

    # ---- one row ----------------------------------------------------------------------
    def build_row(
        self,
        entity: Entity,
        index: int,
        used: Optional[dict[str, set]] = None,
        *,
        parent_index: Optional[int] = None,
        parent_key: Optional[tuple] = None,
        batch: Optional[int] = None,
    ) -> dict[str, Any]:
        """Row ``index`` (0-based) of ``entity``. ``used`` tracks unique values already taken."""
        used = {} if used is None else used
        period = self.layout.period.get(entity.name)
        if period is not None:  # period seeding: the row depends on (day, k), not on its place in the run
            day, k = period.locate(index)
            rng = stream(self.config.seed, entity.name, "day", day.isoformat(), k)
            period_day = (entity.name, period.field, day.isoformat())
        else:
            rng = stream(self.config.seed, entity.name, index)
            period_day = None
        fanout = self.layout.via.get(entity.name)
        within = None
        if fanout is not None:
            if parent_index is None:
                parent_index, within = self.layout.parent_of(entity.name, index)
                parent_key = self.keys(fanout.parent, fanout.parent_key)[parent_index]
            else:
                within = index - self.layout.children_of(entity.name, parent_index).start + 1

        # foreign keys: column -> value
        fk: dict[str, Any] = {}
        for rel in self.schema.relationships:
            if rel.child != entity.name:
                continue
            key = parent_key if rel is fanout else self._pick_parent(entity, rel, index, rng)
            for column, value in zip(rel.child_key, key if key is not None else [None] * len(rel.child_key)):
                fk[column] = value

        row: dict[str, Any] = {}
        # set after the foreign keys: building a parent's rows above runs build_row for the parent
        self._period_day = period_day
        for f in entity.fields:
            if f.name in fk:
                row[f.name] = fk[f.name]
            elif fanout is not None and self._is_sequence(entity, f, fk):
                row[f.name] = within
            elif self.null_rate and self._may_be_empty(entity, f) and rng.random() < self.null_rate:
                row[f.name] = None
            else:
                row[f.name] = self._value(entity, f, rng, index, used)
        apply_rules(self, self.schema, entity, row, rng, index)
        if entity.stream and self.config.mode == "pipeline":  # an event: place it on the timeline
            where = stream_mode.locate(self.config, index) if batch is None else None
            stream_mode.apply_timing(self.schema, self.config, entity, row, stream(self.config.seed, entity.name, index, "timing"),
                                     where[0] if where else batch, where[1:] if where else None)
        row["_row_id"] = f"{entity.name}:{index + 1}"
        row["_position"] = index + 1
        return row

    def extra_event(self, entity_name: str, batch: int, i: int) -> dict[str, Any]:
        """A further clean event for ``batch`` (used for a volume spike). Distinct from every normal event."""
        entity = self.schema.entity(entity_name)
        return self.build_row(entity, self.layout.counts[entity_name] + batch * 100_000 + i, batch=batch)

    def child_rows(self, rel: Relationship, parent_index: int, parent_key: tuple) -> Iterator[dict[str, Any]]:
        """The child rows of one parent, rebuilt on their own (the parent row may not exist yet).

        Used for derived sums: the same rows ``rows(child)`` will yield later, since a row only
        depends on the seed and its index.
        """
        child = self.schema.entity(rel.child)
        used: dict[str, set] = {}
        for i in self.layout.children_of(rel.child, parent_index):
            yield self.build_row(child, i, used, parent_index=parent_index, parent_key=parent_key)

    def _pick_parent(self, entity: Entity, rel: Relationship, index: int, rng) -> Optional[tuple]:
        """Foreign key for a child that is not placed under a parent by its volume."""
        dist = self._dist(entity, rel.child_key[0])
        if dist is not None and dist.type == "optional_parent":
            if rng.random() < dist.null_rate:
                return None
        elif rel.optional_parent and self.null_rate and rng.random() < self.null_rate:
            return None  # sparse profile: an optional parent is often absent
        pool = self.keys(rel.parent, rel.parent_key)
        if not pool:
            raise ValueError(f"{entity.name}.{'/'.join(rel.child_key)}: parent {rel.parent!r} has no rows")
        unique_child = rel.cardinality == "one_to_one" or entity.field(rel.child_key[0]).unique
        if unique_child:  # each parent at most once: take parents in order
            if index >= len(pool):
                raise ValueError(f"{entity.name} has more rows than {rel.parent} for one-to-one {rel.relationship_id}")
            return pool[index]
        return pool[rng.randrange(len(pool))]

    def _may_be_empty(self, entity: Entity, f: Field) -> bool:
        """Optional plain field that no key or rule depends on."""
        return (not f.required and not f.unique and f.name not in entity.primary_key
                and f.name not in self._rule_fields[entity.name])

    @staticmethod
    def _is_sequence(entity: Entity, f: Field, fk: dict) -> bool:
        """Integer key column of a child (e.g. line_no) that counts 1, 2, 3 within each parent."""
        return f.type == "integer" and f.name in entity.primary_key and f.name not in fk

    def _dist(self, entity: Entity, field_name: str) -> Optional[Distribution]:
        d = self.config.distributions
        found = d.get(f"{entity.name}.{field_name}")
        if found is None and len(self.schema.entities) == 1:
            found = d.get(field_name)
        return found

    def _bounds(self, entity: Entity, field_name: str) -> Optional[tuple[str, str]]:
        day = getattr(self, "_period_day", None)
        if day is not None and day[0] == entity.name and day[1] == field_name:
            return day[2], day[2]
        dr = self.config.date_range
        if dr is not None and dr.field == f"{entity.name}.{field_name}":
            return dr.start, dr.end
        return None

    def _container(self, entity: Entity, f: FieldSpec, rng, index: int, path: str) -> Any:
        """Array or nested object: recurse into its items or fields. ``path`` names it for distributions."""
        if f.type == "object":
            return {sub.name: self._nested(entity, sub, rng, index, f"{path}.{sub.name}") for sub in f.fields}
        count = self._dist(entity, f"{path}.count")  # P03 style: "tags.count" sets the array length
        low = 0 if f.min_items is None else f.min_items
        high = low + 3 if f.max_items is None else f.max_items
        size = (generate_value(FieldSpec(type="integer", min=low, max=high), rng, count, index=index)
                if count is not None else rng.randint(low, high))
        item = f.items
        if item.type == "category" and item.enum and size <= len(item.enum):
            return rng.sample(item.enum, size)  # a small set of labels: no label twice in one array
        out: list = []
        for _ in range(size):
            value = self._nested(entity, item, rng, index, f"{path}[]")
            for _ in range(_MAX_REDRAWS if f.unique_items else 0):
                if value not in out:
                    break
                value = self._nested(entity, item, rng, index, f"{path}[]")
            out.append(value)
        return out

    def _nested(self, entity: Entity, spec: FieldSpec, rng, index: int, path: str) -> Any:
        """A value inside a container: no keys or uniqueness, but distributions and nesting apply."""
        if spec.type in ("array", "object"):
            return self._container(entity, spec, rng, index, path)
        return generate_value(spec, rng, self._dist(entity, path), index=index, bounds=self._bounds(entity, path))

    def _value(self, entity: Entity, f: Field, rng, index: int, used: dict[str, set]) -> Any:
        if f.type in ("array", "object"):
            return self._container(entity, f, rng, index, f.name)
        f = _with_country_hint(f)
        dist = self._dist(entity, f.name)
        bounds = self._bounds(entity, f.name)
        must_be_unique = f.unique or entity.primary_key == [f.name]
        if not must_be_unique:
            return generate_value(f, rng, dist, index=index, bounds=bounds)
        taken = used.setdefault(f.name, set())
        for _ in range(_MAX_REDRAWS):
            value = generate_value(f, rng, dist, index=index, bounds=bounds)
            if value not in taken:
                taken.add(value)
                return value
        raise ValueError(
            f"{entity.name}.{f.name}: cannot find {self.layout.counts[entity.name]} distinct values "
            f"(value space too small for its pattern or range)"
        )


_COUNTRY_NAMES = ("country_code", "country_iso", "country_iso2", "iso_country", "country")


def _with_country_hint(f: Field) -> Field:
    """A free string field named like a country code (no enum, pattern or semantic type) gets any ISO 3166-1
    alpha-2 code, so every country can be generated (an enum or pattern still narrows it)."""
    if (f.type != "string" or f.semantic_type or f.pattern or f.enum
            or f.name.lower() not in _COUNTRY_NAMES):
        return f
    if (f.max_length is not None and f.max_length < 2) or (f.min_length or 0) > 2:
        return f
    if f.name.lower() == "country" and f.max_length != 2:
        return f  # "country" could be a name; only a 2-character column is a code
    return f.model_copy(update={"semantic_type": "country.code"})


def _fields_used_by_rules(schema: Schema, entity: str) -> set[str]:
    """Names of an entity's fields that a rule reads or writes. Sparse mode never empties these."""
    used: set[str] = set()
    for rule in schema.rules:
        if rule.entity != entity:
            continue
        extra = rule.model_extra or {}
        for key in ("target", "left", "right", "field", "start", "end", "reference"):
            if isinstance(extra.get(key), str):
                used.add(extra[key])
        used.update(extra.get("operands", []))
        when = extra.get("when")
        if isinstance(when, dict) and isinstance(when.get("field"), str):
            used.add(when["field"])
        if rule.type == "status_dependent" and "cases" not in extra and isinstance(extra.get("field"), str):
            used.add(extra["field"])  # short form: the constrained field
        for case in extra.get("cases", []) if isinstance(extra.get("cases"), list) else []:
            if isinstance(case, dict):
                used.update(n for n in [*case.get("required", []), *case.get("allowed", {})] if isinstance(n, str))
    return used
