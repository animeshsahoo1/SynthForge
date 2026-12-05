"""The runner's two defect stages: module 1's generator feeding module 2's defect engine.

    plan = make_plan(schema, config)                          # Stages.make_plan
    rows, ledger = inject(schema, config, plan, "loans", _)   # Stages.inject, one entity at a time

``make_plan`` generates every entity, lets the engine decide and apply the defects, and keeps the result;
``inject`` hands back one entity's rows and ledger rows. Same schema, config and seed give the same rows and the
same ledger. Dataset (ETL) mode only; API and pipeline configs use the engine's providers.

The engine works on whole tables held in memory (module 2's note, limit G6), fine up to a few hundred thousand rows.

API and pipeline configs have their own entry points, ``make_api_plan`` and ``make_pipeline_plan``: they build the clean
request bodies or the clean timed events with module 1 and hand them to the engine's providers.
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
from synthforge.defects.providers import api, pipeline
from synthforge.generate import ConfigError, extra_event, generate
from synthforge.generate import stream as stream_mode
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
    """The organisers' catalog plus our own extra defect types (FAQ Q24)."""
    catalog = load_catalog(DATA / "defect_catalog.json")
    extra = DATA / "extra_defect_catalog.json"
    if extra.is_file():
        catalog.update({k: v for k, v in load_catalog(extra).items() if k not in catalog})
    return catalog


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

    return InjectionPlan(applied_rules=result.report["applied_rules"], report=result.report, rows=result.rows,
                         ledger=[entry.as_record() for entry in result.ledger], clean_rows=clean)


def inject(schema, config, plan: InjectionPlan, entity_name: str,
           rows: Iterable[dict] = ()) -> tuple[list[dict], list[dict]]:
    """One entity's rows after injection, and the ledger rows for it. ``rows`` (clean) is not needed: the plan has them."""
    if entity_name not in plan.rows:
        raise KeyError(f"no entity {entity_name!r} in the plan")
    return plan.rows[entity_name], [r for r in plan.ledger if r["entity"] == entity_name]


def make_api_plan(schema, config) -> api.ApiResult:
    """API mode: generate the clean request and response bodies the config needs, then add the defects.

    Returns the engine's ``ApiResult``: ``cases`` (one per request or response, with the expected status and errors),
    ``ledger`` and ``shortfalls``. Each body holds only its schema fields plus the internal tag ``_case_id``.
    """
    raw_schema, raw_config = _raw(schema), _raw(config)
    if raw_config.get("mode") != "api" or "api" not in raw_config:
        raise ConfigError(["mode: make_api_plan needs a config with mode 'api' and an 'api' section"])
    model, settings = engine_schema.parse_schema(raw_schema), engine_config.parse_config(raw_config)
    sizes = api.layout(model, settings)  # clean bodies the config needs, per entity
    sized = dict(raw_config, volume={e.name: sizes.get(e.name, 0) for e in model.entities})
    rows = {name: list(generate(raw_schema, sized, name)) for name in sizes}
    return api.run(model, settings, _catalog(), rows, _profile(settings.profile), pack_id=settings.config_id)


def make_pipeline_plan(schema, config, next_schema=None) -> pipeline.PipelineResult:
    """Pipeline mode: generate the clean timed events, then add batch and event defects.

    Returns the engine's ``PipelineResult``: ``partitions`` (path to rows in arrival order), ``checkpoints``, ``ledger``,
    ``shortfalls``. ``next_schema`` is the schema events drift to (needed when the config's SCHEMA_DRIFT names a
    ``to_schema`` file). Each delivered event carries the internal tags ``_batch``, ``_position`` and ``_row_id``.
    """
    raw_schema, raw_config = _raw(schema), _raw(config)
    if raw_config.get("mode") != "pipeline" or "pipeline" not in raw_config:
        raise ConfigError(["mode: make_pipeline_plan needs a config with mode 'pipeline' and a 'pipeline' section"])
    model, settings = engine_schema.parse_schema(raw_schema), engine_config.parse_config(raw_config)
    entity = stream_mode.stream_entity(Schema.model_validate(raw_schema)).name
    events = list(generate(raw_schema, raw_config, entity))
    if next_schema is not None and not isinstance(next_schema, engine_schema.Schema):
        next_schema = engine_schema.parse_schema(_raw(next_schema))
    return pipeline.run(model, settings, _catalog(), events, _profile(settings.profile),
                        new_event=lambda batch, i: extra_event(raw_schema, raw_config, entity, batch, i),
                        next_schema=next_schema, pack_id=settings.config_id)


def default_stages(validate=None):
    """The runner's stages wired to the real generator and defect engine: ``run(schema, config, out, default_stages())``.

    ``validate`` is module 4's validator (a function from the pack folder to its results), when it exists.
    """
    from synthforge.runner import Stages  # imported here: the runner does not need the planner to be importable

    return Stages(make_plan=make_plan, generate=generate, inject=inject, validate=validate, volume=None, generate_chunk=None)
