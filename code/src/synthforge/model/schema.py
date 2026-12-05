"""Canonical schema model: tables, fields, relationships, rules.

Mirrors the organisers' ``*.canonical.json`` files (How_To_Use_Data.md, Part D).
Shape is checked here; meaning (generation, validation) lives in other modules.
"""

from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field as PField, model_validator

FieldType = Literal[
    "integer", "decimal", "boolean", "string", "text", "date", "timestamp",
    "uuid", "email", "url", "category", "array", "object",
]
Cardinality = Literal["one_to_one", "one_to_many"]

# A bound is a number for numeric fields and an ISO string for date/timestamp fields.
Bound = Union[int, float, str]


class FieldSpec(BaseModel):
    """Type and constraints of a value, without a name. Also used for array ``items``."""

    model_config = ConfigDict(extra="forbid")

    type: FieldType
    required: bool = False
    unique: bool = False
    default: Any = None
    description: str = ""
    min: Optional[Bound] = None
    max: Optional[Bound] = None
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    scale: Optional[int] = None
    pattern: Optional[str] = None
    enum: Optional[list[Any]] = None
    items: Optional["FieldSpec"] = None
    min_items: Optional[int] = None
    max_items: Optional[int] = None
    unique_items: Optional[bool] = None  # no value twice in the array
    fields: Optional[list["Field"]] = None  # nested object
    csv_delimiter: Optional[str] = None
    semantic_type: Optional[str] = None  # generation hint, e.g. person.email

    @model_validator(mode="after")
    def _check_shape(self) -> "FieldSpec":
        for lo, hi in (("min", "max"), ("min_length", "max_length"), ("min_items", "max_items")):
            a, b = getattr(self, lo), getattr(self, hi)
            if a is None or b is None:
                continue
            comparable = (isinstance(a, (int, float)) and isinstance(b, (int, float))) or (
                isinstance(a, str) and isinstance(b, str)  # ISO dates compare as text
            )
            if comparable and a > b:
                raise ValueError(f"{lo} ({a}) is greater than {hi} ({b})")
        if self.enum is not None and len(self.enum) == 0:
            raise ValueError("enum is empty")
        if self.type == "array" and self.items is None:
            raise ValueError("array field needs 'items'")
        if self.type == "object" and not self.fields:
            raise ValueError("object field needs 'fields'")
        return self


class Field(FieldSpec):
    """A named field of an entity (or of a nested object)."""

    name: str


class StreamConfig(BaseModel):
    """Pipeline settings for event entities (stage 2)."""

    model_config = ConfigDict(extra="allow")

    event_key: Optional[str] = None
    event_time_field: Optional[str] = None
    ingest_time_field: Optional[str] = None
    checkpoint_field: Optional[str] = None
    schema_version_field: Optional[str] = None
    delivery_fields: list[str] = PField(default_factory=list)


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str = ""
    primary_key: list[str] = PField(default_factory=list)
    fields: list[Field]
    stream: Optional[StreamConfig] = None

    def field(self, name: str) -> Field:
        for f in self.fields:
            if f.name == name:
                return f
        raise KeyError(f"{self.name} has no field {name!r}")

    @model_validator(mode="after")
    def _check_keys(self) -> "Entity":
        names = [f.name for f in self.fields]
        dupes = {n for n in names if names.count(n) > 1}
        if dupes:
            raise ValueError(f"entity {self.name!r}: duplicate field names {sorted(dupes)}")
        missing = [k for k in self.primary_key if k not in names]
        if missing:
            raise ValueError(f"entity {self.name!r}: primary key fields not defined: {missing}")
        return self


class Relationship(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relationship_id: str
    parent: str
    parent_key: list[str]
    child: str
    child_key: list[str]
    cardinality: Cardinality
    optional_parent: bool = False
    description: str = ""


class Rule(BaseModel):
    """Cross-field or derived rule.

    Only the common keys are typed. Type-specific parameters (``left``/``operator``/
    ``right`` for compare, ``operands`` for derived_product, ``when`` for
    conditional_required, ...) are kept as extra attributes; module 4 reads them.
    """

    model_config = ConfigDict(extra="allow")

    rule_id: str
    entity: str
    type: str
    description: str = ""


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_version: str = "1.0"
    schema_id: str
    schema_version: str
    title: str = ""
    description: str = ""
    entities: list[Entity]
    relationships: list[Relationship] = PField(default_factory=list)
    rules: list[Rule] = PField(default_factory=list)
    api: Optional[dict[str, Any]] = None  # API contract info (stage 2, module 3)

    def entity(self, name: str) -> Entity:
        for e in self.entities:
            if e.name == name:
                return e
        raise KeyError(f"no entity {name!r}")

    def relationship(self, relationship_id: str) -> Relationship:
        for r in self.relationships:
            if r.relationship_id == relationship_id:
                return r
        raise KeyError(f"no relationship {relationship_id!r}")

    @model_validator(mode="after")
    def _check_references(self) -> "Schema":
        by_name = {e.name: e for e in self.entities}
        if len(by_name) != len(self.entities):
            raise ValueError("duplicate entity names")
        ids = [r.relationship_id for r in self.relationships]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate relationship ids")
        for r in self.relationships:
            for side, ent, key in (("parent", r.parent, r.parent_key), ("child", r.child, r.child_key)):
                if ent not in by_name:
                    raise ValueError(f"{r.relationship_id}: {side} entity {ent!r} does not exist")
                for k in key:
                    if k not in {f.name for f in by_name[ent].fields}:
                        raise ValueError(f"{r.relationship_id}: {side} key {ent}.{k} does not exist")
            if len(r.parent_key) != len(r.child_key):
                raise ValueError(f"{r.relationship_id}: parent_key and child_key differ in length")
        rule_ids = [r.rule_id for r in self.rules]
        if len(set(rule_ids)) != len(rule_ids):
            raise ValueError("duplicate rule ids")
        for rule in self.rules:
            if rule.entity not in by_name:
                raise ValueError(f"{rule.rule_id}: entity {rule.entity!r} does not exist")
        return self


FieldSpec.model_rebuild()
Field.model_rebuild()
