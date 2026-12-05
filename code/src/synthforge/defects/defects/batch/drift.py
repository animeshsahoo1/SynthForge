"""SCHEMA_DRIFT: from a given batch on, records follow a newer schema version."""
import copy
from decimal import Decimal

from ...adapters.schema import Field
from ...fields import quantize
from ...ledger import LedgerEntry, record_ref
from .stream import Stream

UNIT_FACTORS = {("kg", "grams"): 1000, ("km", "metres"): 1000, ("seconds", "millis"): 1000,
                ("pct", "ratio"): Decimal("0.01"), ("percent", "ratio"): Decimal("0.01")}


def derive_entity(entity, rules: list, version: str):
    """A next version for a config that names none (schema_drift profile): rename one field, add an optional one."""
    used = {entity.stream[k] for k in ("event_time_field", "ingest_time_field", "checkpoint_field",
                                        "schema_version_field")} | set(entity.primary_key)
    for rule in rules:
        used.update(str(v) for v in rule.values() if isinstance(v, str))
    newer = copy.deepcopy(entity)
    target = next((f for f in newer.fields if f.name not in used and f.required
                   and f.type in ("integer", "decimal", "string", "category")), None)
    if target is not None:
        target.name = f"{target.name}_v2"
    newer.field(entity.stream["schema_version_field"]).enum = [next_version(version)]
    newer.fields.append(Field("added_in_drift", "string", required=False, max_length=20))
    return newer


def next_version(version: str) -> str:
    return f"{int(version.split('.')[0]) + 1}.0.0"


def mapping(old, new) -> dict:
    """new field name -> (old field name or None, multiplier)."""
    old_names = {f.name for f in old.fields}
    removed = [f for f in old.fields if f.name not in {g.name for g in new.fields}]
    out = {}
    for f in new.fields:
        if f.name in old_names:
            out[f.name] = (f.name, 1)
            continue
        stem, _, unit = f.name.rpartition("_")
        match = next((r for r in removed if r.name.rpartition("_")[0] == stem and r.required == f.required), None) \
            or next((r for r in removed if f.name.startswith(r.name)), None)
        if match is None:
            out[f.name] = (None, 1)
        else:
            removed.remove(match)
            out[f.name] = (match.name, UNIT_FACTORS.get((match.name.rpartition("_")[2], unit), 1))
    return out


def _fresh(f, rng):
    if not f.required and rng.random() < 0.5:
        return None
    if f.type in ("integer", "decimal"):
        low, high = f.min if f.min is not None else 0, f.max if f.max is not None else 100
        return quantize(round(rng.uniform(low, high), f.scale or 0), f)
    if f.enum:
        return rng.choice(f.enum)
    return "drift" if f.type in ("string", "text", "category") else None


def convert(row: dict, old, new, names: dict, rng) -> None:
    """Rewrite one record, in place, into the newer shape."""
    out = {}
    for f in new.fields:
        source, factor = names[f.name]
        if source is None:
            value = _fresh(f, rng)
            if value is not None:
                out[f.name] = value
        elif source in row:
            value = row[source]
            if value is not None and factor != 1:
                value = Decimal(str(value)) * Decimal(str(factor))
                if f.type == "decimal":
                    value = quantize(value, f)
            if value is not None and f.type == "integer":
                value = int(value)
            elif value is not None and f.type in ("string", "text") and not isinstance(value, str):
                value = str(value)
            out[f.name] = value
    row.clear()
    row.update(out)


def apply(stream: Stream, rule, new_entity, new_version: str, rng) -> list:
    first = stream.check_batch(rule.target["from_batch"])
    names = mapping(stream.entity, new_entity)
    renamed = [f"{source} -> {name}" for name, (source, _) in names.items() if source and source != name]
    added = [name for name, (source, _) in names.items() if source is None]
    notes = "; ".join(renamed + ([f"{', '.join(added)} added"] if added else []))
    entries = []
    for n in range(first, len(stream.batches)):
        if n in stream.missing:  # never delivered: nothing to record
            continue
        for row in stream.batches[n]:
            if id(row) in stream.copies:  # a re-delivered message keeps the shape it was first sent in
                continue
            ref, old_version = record_ref(row, stream.entity), row[stream.version]
            convert(row, stream.entity, new_entity, names, rng)
            row[stream.version] = new_version
            stream.reserved.add(id(row))
            entries.append(LedgerEntry(rule.id, "bad", rule.defect_id, stream.entity.name, "schema_conformance",
                                       record_ref=ref, field=stream.version, original_value=old_version,
                                       injected_value=new_version, notes=notes, row=row))
    return entries
