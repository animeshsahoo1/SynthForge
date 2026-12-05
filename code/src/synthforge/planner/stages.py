"""The runner's two defect stages: module 1's generator feeding module 2's defect engine.

    plan = make_plan(schema, config)                          # Stages.make_plan
    rows, ledger = inject(schema, config, plan, "loans", _)   # Stages.inject, one entity at a time

``make_plan`` generates every entity, lets the engine decide and apply the defects, and keeps the result;
``inject`` hands back one entity's rows and ledger rows. Same schema, config and seed give the same rows and the
same ledger. Dataset (ETL) mode only; API and pipeline configs use the engine's providers.

The engine works on whole tables held in memory (module 2's note, limit G6), fine up to a few hundred thousand rows.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping, Union

from synthforge.defects import engine
from synthforge.defects.adapters import config as engine_config
from synthforge.defects.adapters import schema as engine_schema
from synthforge.defects.catalog import load_catalog
from synthforge.generate import generate
from synthforge.model import Config, Schema

DATA = Path(__file__).resolve().parents[1] / "defects" / "data"  # the organisers' catalog and profiles, bundled


@dataclass
class InjectionPlan:
    """Everything the engine decided and did. The runner treats it as opaque, except ``applied_rules``."""

    applied_rules: list
    report: dict
    rows: dict[str, list[dict]]
    ledger: list[dict]
    clean_rows: dict[str, list[dict]] = field(repr=False, default_factory=dict)

    @property
    def shortfalls(self) -> list:
        return self.report["shortfalls"]


def _raw(value: Union[Mapping[str, Any], Schema, Config]) -> dict:
    """Plain dict of a schema or config, whether given as a dict or as a typed model."""
    if isinstance(value, (Schema, Config)):
        return value.model_dump(mode="json", by_alias=True, exclude_none=True)
    return dict(value)


@lru_cache(maxsize=1)
def _catalog() -> dict:
    return load_catalog(DATA / "defect_catalog.json")


def _profile(name: str) -> dict:
    path = DATA / "profiles" / f"{name}.json"
    return json.loads((path if path.is_file() else DATA / "profiles" / "custom.json").read_text(encoding="utf-8"))


def make_plan(schema: Union[Mapping[str, Any], Schema], config: Union[Mapping[str, Any], Config]) -> InjectionPlan:
    """Generate clean data, decide the defects and apply them."""
    raw_schema, raw_config = _raw(schema), _raw(config)
    mode = raw_config.get("mode", "dataset")
    if mode != "dataset":
        raise NotImplementedError(f"mode {mode!r}: use synthforge.defects.providers.api / .pipeline")
    model, settings = engine_schema.parse_schema(raw_schema), engine_config.parse_config(raw_config)

    clean = {e.name: list(generate(raw_schema, raw_config, e.name)) for e in model.entities}
    plan = engine.make_plan(model, settings, _catalog(), clean, _profile(settings.profile))
    result = engine.inject(model, settings, _catalog(), clean, plan, pack_id=settings.config_id)

    for rows in result.rows.values():  # positions in the delivered data (the ledger's record_position)
        for position, row in enumerate(rows, start=1):
            row["_position"] = position
    return InjectionPlan(applied_rules=result.report["applied_rules"], report=result.report, rows=result.rows,
                         ledger=[entry.as_record() for entry in result.ledger], clean_rows=clean)


def inject(schema, config, plan: InjectionPlan, entity_name: str,
           rows: Iterable[dict] = ()) -> tuple[list[dict], list[dict]]:
    """One entity's rows after injection, and the ledger rows for it. ``rows`` (clean) is not needed: the plan has them."""
    if entity_name not in plan.rows:
        raise KeyError(f"no entity {entity_name!r} in the plan")
    return plan.rows[entity_name], [r for r in plan.ledger if r["entity"] == entity_name]
