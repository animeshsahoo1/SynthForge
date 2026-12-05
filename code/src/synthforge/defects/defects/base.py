"""Common interface of every defect. Subclasses are grouped by what they act on, never by mode."""
from dataclasses import dataclass
from dataclasses import field as dc_field

from ..adapters.rng import stream


@dataclass
class Planned:
    """One defect on one target, chosen by the planner."""
    rule_id: str
    defect_id: str
    entity: str
    index: int | None = None  # index into the clean rows of the entity
    field: str | None = None
    params: dict = dc_field(default_factory=dict)
    rule: str | None = None  # schema rule id
    relationship: str | None = None
    side: str | None = None  # boundary side
    sequence: int = 0  # n-th use of this config rule, for cycling variants


@dataclass
class Context:
    schema: object
    config: object
    catalog: dict
    rows: dict  # entity -> list of row dicts, mutated in place
    originals: dict  # entity -> list of the same row objects in their original order
    cache: dict = dc_field(default_factory=dict)

    def rng(self, *parts):
        return stream(self.config.seed, "defects", *parts)

    def row(self, planned: Planned) -> dict:
        return self.originals[planned.entity][planned.index]


class Defect:
    defect_id = ""
    case_class = "bad"
    scope = ""  # value | record | relationship | rule | batch
    check = ""

    def expected_check(self, planned: Planned, schema) -> str:
        return self.check

    def is_eligible(self, ctx: Context, planned: Planned) -> bool:
        """Can this defect be applied to this target and produce exactly its expected check?"""
        raise NotImplementedError

    def claim(self, ctx: Context, planned: Planned) -> None:
        """Called when the planner takes a target, for defects that use up something shared."""

    def apply(self, ctx: Context, planned: Planned) -> list:
        """Change the rows and return the ledger entries."""
        raise NotImplementedError
