# STAND-IN: replaced at merge by person 1 (synthforge.model)
"""Canonical JSON schema loaded into plain dataclasses."""
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Field:
    name: str
    type: str
    required: bool = False
    unique: bool = False
    min: object = None
    max: object = None
    min_length: int | None = None
    max_length: int | None = None
    scale: int | None = None
    pattern: str | None = None
    enum: list | None = None
    items: "Field | None" = None
    min_items: int | None = None
    max_items: int | None = None
    unique_items: bool | None = None
    fields: list = field(default_factory=list)
    csv_delimiter: str = "|"


@dataclass
class Entity:
    name: str
    primary_key: list
    fields: list
    stream: dict | None = None

    def field(self, path: str) -> Field:
        """Look up a field by name or dotted path (vehicle.plate)."""
        fields, found = self.fields, None
        for part in path.split("."):
            found = next((f for f in fields if f.name == part), None)
            if found is None:
                raise KeyError(f"{self.name} has no field {path!r}")
            fields = found.fields
        return found


@dataclass
class Relationship:
    relationship_id: str
    parent: str
    parent_key: list
    child: str
    child_key: list
    cardinality: str = "one_to_many"
    optional_parent: bool = False


@dataclass
class Schema:
    schema_id: str
    schema_version: str
    entities: list
    relationships: list
    rules: list  # plain dicts, as in the canonical file

    def entity(self, name: str) -> Entity:
        for e in self.entities:
            if e.name == name:
                return e
        raise KeyError(f"unknown entity {name!r}")

    def relationship(self, relationship_id: str) -> Relationship:
        for r in self.relationships:
            if r.relationship_id == relationship_id:
                return r
        raise KeyError(f"unknown relationship {relationship_id!r}")

    def rule(self, rule_id: str) -> dict:
        for r in self.rules:
            if r["rule_id"] == rule_id:
                return r
        raise KeyError(f"unknown rule {rule_id!r}")


def _field(raw: dict) -> Field:
    known = {k: raw[k] for k in Field.__dataclass_fields__ if k in raw and k not in ("items", "fields")}
    known.setdefault("name", "item")
    if "items" in raw:
        known["items"] = _field(raw["items"])
    if "fields" in raw:
        known["fields"] = [_field(f) for f in raw["fields"]]
    return Field(**known)


def parse_schema(raw: dict) -> Schema:
    return Schema(
        schema_id=raw["schema_id"],
        schema_version=raw["schema_version"],
        entities=[
            Entity(e["name"], list(e.get("primary_key", [])), [_field(f) for f in e["fields"]], e.get("stream"))
            for e in raw["entities"]
        ],
        relationships=[
            Relationship(**{k: r[k] for k in Relationship.__dataclass_fields__ if k in r})
            for r in raw.get("relationships", [])
        ],
        rules=list(raw.get("rules", [])),
    )


def load_schema(path) -> Schema:
    return parse_schema(json.loads(Path(path).read_text(encoding="utf-8")))
