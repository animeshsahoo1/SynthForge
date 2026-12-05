"""Check a generation config against its schema before any row is made.

Every problem is collected and reported together, each as ``where: what is wrong``, so the
user can fix the whole config in one pass. ``check_config`` raises ``ConfigError``.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from synthforge.model import ChildVolume, Config, Distribution, FieldSpec, Schema

_NUMERIC = {"integer", "decimal"}
_NOT_VALUE_TYPES = {"array", "object"}  # a distribution picks scalar values only


class ConfigError(ValueError):
    """The config does not fit the schema. ``problems`` lists every ``where: reason`` line."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


def check_config(schema: Schema, config: Config) -> None:
    problems: list[str] = []
    if config.mode == "dataset":  # pipeline and API configs keep volume and targets elsewhere (stage 2)
        _check_volumes(schema, config, problems)
    _check_distributions(schema, config, problems)
    _check_date_range(schema, config, problems)
    if problems:
        raise ConfigError(problems)


# ---- volume ---------------------------------------------------------------------------------

def _check_volumes(schema: Schema, config: Config, problems: list[str]) -> None:
    names = {e.name for e in schema.entities}
    for name in config.volume:
        if name not in names:
            problems.append(f"volume.{name}: no such entity (entities are {sorted(names)})")
    for entity in schema.entities:
        volume = config.volume.get(entity.name)
        where = f"volume.{entity.name}"
        if volume is None:
            if entity.name not in _period_entities(config):
                problems.append(f"{where}: no volume given for entity {entity.name!r}")
        elif isinstance(volume, int):
            if volume < 0:
                problems.append(f"{where}: {volume} is negative")
        else:
            _check_child_volume(schema, entity.name, volume, where, problems)
    # a child with plain rows needs parents to point at
    for rel in schema.relationships:
        child, parent = config.volume.get(rel.child), config.volume.get(rel.parent)
        if isinstance(child, int) and isinstance(parent, int) and child > 0 and parent == 0 and not rel.optional_parent:
            problems.append(f"volume.{rel.child}: {child} rows need parents, but {rel.parent} has 0 rows ({rel.relationship_id})")
        if isinstance(child, int) and isinstance(parent, int) and rel.cardinality == "one_to_one" and child > parent:
            problems.append(f"volume.{rel.child}: {child} rows but only {parent} {rel.parent} for one-to-one {rel.relationship_id}")


def _period_entities(config: Config) -> set[str]:
    """Entities whose size comes from period_seeding (see relations.PeriodPlan)."""
    raw = (config.model_extra or {}).get("period_seeding")
    items = raw if isinstance(raw, list) else [raw] if raw else []
    return {str(i["field"]).split(".", 1)[0] for i in items if isinstance(i, dict) and isinstance(i.get("field"), str)}


def _check_child_volume(schema: Schema, entity: str, volume: ChildVolume, where: str, problems: list[str]) -> None:
    ids = {r.relationship_id: r for r in schema.relationships}
    rel = ids.get(volume.relationship)
    if rel is None:
        problems.append(f"{where}: relationship {volume.relationship!r} does not exist (have {sorted(ids)})")
        return
    if rel.child != entity:
        problems.append(f"{where}: {rel.relationship_id} is for {rel.child!r}, not {entity!r}")
    if volume.per_parent is not None and volume.per_parent.min < 0:
        problems.append(f"{where}.per_parent.min: {volume.per_parent.min} is negative")
    if rel.cardinality == "one_to_one" and volume.per_parent is not None and volume.per_parent.max > 1:
        problems.append(f"{where}.per_parent.max: {rel.relationship_id} is one-to-one, at most 1 child per parent")
    if rel.cardinality == "one_to_many" and volume.per_parent_probability is not None:
        problems.append(f"{where}: per_parent_probability is for one-to-one; {rel.relationship_id} is one-to-many, use per_parent")


# ---- distributions ----------------------------------------------------------------------------

def find_field(schema: Schema, key: str) -> Optional[tuple[str, FieldSpec]]:
    """Resolve ``entity.field``, a bare ``field`` (single-entity schemas) or a nested ``a.b`` path.

    ``<array field>.count`` stands for the array's length and resolves to an integer spec.
    """
    parts = key.split(".")
    tries = []
    if parts[0] in {e.name for e in schema.entities}:
        tries.append((parts[0], parts[1:]))
    if len(schema.entities) == 1:
        tries.append((schema.entities[0].name, parts))
    for entity_name, path in tries:
        found = _walk(schema.entity(entity_name).fields, path)
        if found is not None:
            return entity_name, found
        if path and path[-1] == "count":
            parent = _walk(schema.entity(entity_name).fields, path[:-1])
            if parent is not None and parent.type == "array":
                low = 0 if parent.min_items is None else parent.min_items
                high = low + 3 if parent.max_items is None else parent.max_items
                return entity_name, FieldSpec(type="integer", min=low, max=high)
    return None


def _walk(fields, path: list[str]) -> Optional[FieldSpec]:
    spec: Optional[FieldSpec] = None
    for step in path:
        spec = next((f for f in (fields or []) if f.name == step), None)
        if spec is None:
            return None
        fields = spec.fields
    return spec


def _check_distributions(schema: Schema, config: Config, problems: list[str]) -> None:
    for key, dist in config.distributions.items():
        where = f"distributions.{key}"
        found = find_field(schema, key)
        if found is None:
            if config.mode == "dataset":
                problems.append(f"{where}: no such field")
            continue
        entity, spec = found
        if spec.type in _NOT_VALUE_TYPES:
            problems.append(f"{where}: {spec.type} fields cannot have a distribution (use its inner fields)")
            continue
        _check_one(schema, entity, key, spec, dist, where, problems)


def _check_one(schema: Schema, entity: str, key: str, spec: FieldSpec, dist: Distribution,
               where: str, problems: list[str]) -> None:
    kind = dist.type
    if kind in ("normal", "skewed", "sequential") and spec.type not in _NUMERIC:
        problems.append(f"{where}: '{kind}' needs an integer or decimal field, this is {spec.type}")
    if kind == "normal" and dist.stddev is not None and dist.stddev <= 0:
        problems.append(f"{where}.stddev: must be above 0")
    if kind == "skewed":
        if dist.decay is not None and dist.decay <= 0:
            problems.append(f"{where}.decay: must be above 0")
        if dist.min is not None and dist.max is not None and dist.min > dist.max:
            problems.append(f"{where}: min {dist.min} is above max {dist.max}")
    if kind == "sequential" and isinstance(dist.start, str):
        problems.append(f"{where}.start: must be a number")
    if kind == "weighted":
        _check_weights(spec, dist, where, problems)
    if kind == "optional_parent":
        rel = next((r for r in schema.relationships if r.relationship_id == dist.relationship), None)
        field_name = key.split(".")[-1]
        if rel is None:
            problems.append(f"{where}.relationship: {dist.relationship!r} does not exist")
        elif rel.child != entity or field_name not in rel.child_key:
            problems.append(f"{where}: {rel.relationship_id} does not link {entity}.{field_name} to a parent")
    if kind in ("normal", "uniform", "skewed") and spec.type in _NUMERIC:
        lo = max([b for b in (dist.min, spec.min) if isinstance(b, (int, float))], default=None)
        hi = min([b for b in (dist.max, spec.max) if isinstance(b, (int, float))], default=None)
        if lo is not None and hi is not None and lo > hi:
            problems.append(f"{where}: range [{dist.min}, {dist.max}] does not overlap the field's [{spec.min}, {spec.max}]")


def _check_weights(spec: FieldSpec, dist: Distribution, where: str, problems: list[str]) -> None:
    weights = dist.weights or {}
    if any(w < 0 for w in weights.values()):
        problems.append(f"{where}.weights: a weight is negative")
    if weights and sum(weights.values()) <= 0:
        problems.append(f"{where}.weights: all weights are 0")
    allowed = {str(v) for v in spec.enum} if spec.enum else None
    for option in weights:
        if option == "" and not spec.required:
            continue  # an empty option means "leave the optional field blank"
        if allowed is not None and option not in allowed:
            problems.append(f"{where}.weights: {option!r} is not an allowed value {sorted(allowed)}")
        elif allowed is None and spec.type == "integer":
            if not option.lstrip("-").isdigit():
                problems.append(f"{where}.weights: {option!r} is not a whole number")
            elif (spec.min is not None and int(option) < spec.min) or (spec.max is not None and int(option) > spec.max):
                problems.append(f"{where}.weights: {option} is outside the field's range [{spec.min}, {spec.max}]")


# ---- date range -------------------------------------------------------------------------------

def _check_date_range(schema: Schema, config: Config, problems: list[str]) -> None:
    dr = config.date_range
    if dr is None:
        return
    where = "date_range"
    found = find_field(schema, dr.field)
    if found is None:
        problems.append(f"{where}.field: {dr.field!r} is not a field of the schema")
    elif found[1].type not in ("date", "timestamp"):
        problems.append(f"{where}.field: {dr.field!r} is {found[1].type}, not a date or timestamp")
    try:
        start, end = date.fromisoformat(dr.start[:10]), date.fromisoformat(dr.end[:10])
        if start > end:
            problems.append(f"{where}: start {dr.start} is after end {dr.end}")
        elif found is not None and found[1].type in ("date", "timestamp"):
            lo, hi = found[1].min, found[1].max
            if (lo and str(lo)[:10] > dr.end[:10]) or (hi and str(hi)[:10] < dr.start[:10]):
                problems.append(f"{where}: [{dr.start}, {dr.end}] is outside the field's own range [{lo}, {hi}]")
    except ValueError:
        problems.append(f"{where}: start and end must be ISO dates (YYYY-MM-DD)")


__all__ = ["ConfigError", "check_config", "find_field"]
