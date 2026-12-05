"""Generation config model.

Mirrors ``input/generation_config.json`` of the sample packs. Module 1 reads
``seed``, ``volume``, ``date_range``, ``distributions`` and ``profile``. The quality
and defect parts belong to module 2 and are carried through without interpretation,
so they stay tolerant (extra keys allowed).
"""

from __future__ import annotations

from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SchemaRef(BaseModel):
    model_config = ConfigDict(extra="allow")

    path: Optional[str] = None
    format: str = "canonical_json"
    also_available_as: Optional[Union[str, list[str]]] = None


class IntRange(BaseModel):
    min: int
    max: int

    @model_validator(mode="after")
    def _order(self) -> "IntRange":
        if self.min > self.max:
            raise ValueError(f"min ({self.min}) is greater than max ({self.max})")
        return self


class ChildVolume(BaseModel):
    """Row count of a child entity, derived from its parent through a relationship."""

    model_config = ConfigDict(extra="forbid")

    relationship: str
    per_parent: Optional[IntRange] = None           # one-to-many fan-out
    per_parent_probability: Optional[float] = Field(default=None, ge=0, le=1)  # one-to-one

    @model_validator(mode="after")
    def _one_of(self) -> "ChildVolume":
        if (self.per_parent is None) == (self.per_parent_probability is None):
            raise ValueError("give exactly one of per_parent or per_parent_probability")
        return self


# An entity's volume: a plain row count or a relationship-driven count.
Volume = Union[int, ChildVolume]


class DateRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str  # "entity.field"
    start: str
    end: str


class Distribution(BaseModel):
    """Per-field distribution. Which keys apply depends on ``type``."""

    model_config = ConfigDict(extra="allow")  # keep unknown tuning keys

    type: Literal["uniform", "normal", "weighted", "sequential", "skewed", "optional_parent"]
    # Key is "entity.field", or just "field" in single-entity schemas, or a nested path ("tags.count").
    weights: Optional[dict[str, float]] = None      # weighted
    mean: Optional[float] = None                    # normal
    stddev: Optional[float] = None                  # normal
    min: Optional[Union[int, float, str]] = None    # normal, skewed, uniform
    max: Optional[Union[int, float, str]] = None
    start: Optional[Union[int, float, str]] = None  # sequential (number) or time range (ISO text)
    end: Optional[str] = None                       # time range
    step: Optional[Union[int, float]] = None        # sequential
    step_minutes: Optional[int] = None              # time range granularity
    decay: Optional[float] = None                   # skewed
    relationship: Optional[str] = None              # optional_parent
    null_rate: Optional[float] = Field(default=None, ge=0, le=1)  # optional_parent

    @model_validator(mode="after")
    def _needs(self) -> "Distribution":
        need = {
            "weighted": ["weights"],
            "normal": ["mean", "stddev"],
            "sequential": ["start"],
            "skewed": ["min", "max", "decay"],
            "optional_parent": ["relationship", "null_rate"],
        }.get(self.type, [])
        missing = [k for k in need if getattr(self, k) is None]
        if missing:
            raise ValueError(f"distribution '{self.type}' needs {missing}")
        return self


class QualityLevel(BaseModel):
    model_config = ConfigDict(extra="allow")

    bad_pct: Optional[float] = None
    anomaly_pct: Optional[float] = None
    boundary_valid_pct: Optional[float] = None


class QualityMix(BaseModel):
    """Owned by module 2."""

    model_config = ConfigDict(extra="allow")

    precedence: Optional[str] = None
    dataset: Optional[QualityLevel] = None
    entities: dict[str, QualityLevel] = Field(default_factory=dict)
    note: Optional[str] = None


class DefectRule(BaseModel):
    """One entry of ``defects[]``. Owned by module 2."""

    model_config = ConfigDict(extra="allow")

    id: str
    defect_id: str
    target: dict[str, Any] = Field(default_factory=dict)
    count: Optional[int] = None
    percentage: Optional[float] = None
    record_positions: Optional[list[int]] = None
    weight: Optional[float] = None
    params: dict[str, Any] = Field(default_factory=dict)
    note: Optional[str] = None


class BoundaryCase(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    target: dict[str, Any] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)


class Outputs(BaseModel):
    model_config = ConfigDict(extra="allow")

    formats: list[str] = Field(default_factory=list)
    file_naming: Optional[str] = None
    note: Optional[str] = None


class Config(BaseModel):
    # unknown top-level keys are kept, not rejected; "schema" is read through its alias
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    config_id: Optional[str] = None
    config_version: str = "1.0.0"
    description: str = ""
    mode: Literal["dataset", "pipeline", "api"] = "dataset"
    schema_ref: SchemaRef = Field(alias="schema")
    seed: Union[int, str]
    profile: Optional[str] = None
    profile_file: Optional[str] = None
    volume: dict[str, Volume] = Field(default_factory=dict)
    # share of optional fields left empty (the "sparse" profile uses 0.7); None means the profile decides
    optional_field_null_rate: Optional[float] = Field(default=None, ge=0, le=1)
    date_range: Optional[DateRange] = None
    distributions: dict[str, Distribution] = Field(default_factory=dict)
    quality_mix: Optional[QualityMix] = None
    defects: list[DefectRule] = Field(default_factory=list)
    boundary_cases: list[BoundaryCase] = Field(default_factory=list)
    anomaly_checks: list[dict[str, Any]] = Field(default_factory=list)
    defect_options: dict[str, Any] = Field(default_factory=dict)
    pipeline: Optional[dict[str, Any]] = None   # stage 2
    api: Optional[dict[str, Any]] = None        # stage 2
    outputs: Outputs = Field(default_factory=Outputs)

    @field_validator("seed", mode="before")
    @classmethod
    def _seed_is_a_number_or_text(cls, value):
        """The seed is a whole number or non-empty text. True/False, decimals and blanks are mistakes."""
        if isinstance(value, bool) or isinstance(value, float):
            raise ValueError("seed must be a whole number or text, not a boolean or decimal")
        if isinstance(value, str) and not value.strip():
            raise ValueError("seed must not be empty")
        return value

    @property
    def null_rate(self) -> float:
        """Effective share of optional fields left empty: explicit value, else 0.7 for the sparse profile, else 0."""
        if self.optional_field_null_rate is not None:
            return self.optional_field_null_rate
        return 0.7 if self.profile == "sparse" else 0.0
