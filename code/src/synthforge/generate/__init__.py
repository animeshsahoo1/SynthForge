"""Data generation: values, distributions, keys and relationships.

Public entry points for the runner and planner (MODULE1_PLAN.md 3.4):

* ``resolve_volumes(schema, config)``  exact row count per entity, before any row is made
* ``generate(schema, config, entity)`` rows of one entity, streamed in position order

Both accept the schema and config either as typed models or as the plain dicts of the
organisers' JSON files, so the runner can call them as ``Stages.generate`` directly.
Calls with the same schema and config share one context (key pools), so generating the
entities one after another, or again for another output format, does not redo the work.
Same schema, config and seed always give the same rows.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from typing import Any, Iterator, Mapping, Optional, Union

from pydantic import ValidationError

from synthforge.model import Config, Schema

from .check import ConfigError, check_config
from .relations import resolve_volumes as _resolve
from .rows import GenerationContext

_CACHE_SIZE = 4  # contexts kept; each holds the key pools of one run
_contexts: "OrderedDict[str, GenerationContext]" = OrderedDict()
_lock = threading.Lock()


def _models(schema: Union[Schema, Mapping[str, Any]], config: Union[Config, Mapping[str, Any]]) -> tuple[Schema, Config]:
    """Typed models from models or plain dicts, with readable errors for bad dicts."""
    from synthforge.schema_service import SchemaImportError, load_canonical

    if not isinstance(schema, Schema):
        schema = load_canonical(dict(schema))  # raises SchemaImportError with 'path: reason' lines
    if not isinstance(config, Config):
        try:
            config = Config.model_validate(dict(config))
        except ValidationError as exc:
            raise ConfigError([
                f"{'.'.join(str(p) for p in e['loc']) or '(config)'}: {e['msg']}" for e in exc.errors()
            ]) from exc
    return schema, config


def _fingerprint(schema: Schema, config: Config) -> str:
    blob = schema.model_dump_json() + "\x1e" + config.model_dump_json(by_alias=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def get_context(schema: Union[Schema, Mapping[str, Any]], config: Union[Config, Mapping[str, Any]]) -> GenerationContext:
    """The shared context for this schema and config (created and checked on first use)."""
    schema, config = _models(schema, config)
    key = _fingerprint(schema, config)
    with _lock:
        ctx = _contexts.get(key)
        if ctx is not None:
            _contexts.move_to_end(key)
            return ctx
    ctx = GenerationContext(schema, config)  # builds the layout; raises ConfigError for a config that does not fit
    with _lock:
        _contexts[key] = ctx
        while len(_contexts) > _CACHE_SIZE:
            _contexts.popitem(last=False)
    return ctx


def clear_cache() -> None:
    """Forget every cached context (frees the key pools)."""
    with _lock:
        _contexts.clear()


def resolve_volumes(schema: Union[Schema, Mapping[str, Any]], config: Union[Config, Mapping[str, Any]]) -> dict[str, int]:
    """Exact row count per entity, equal to what ``generate`` yields."""
    return dict(get_context(schema, config).layout.counts)


def generate(schema: Union[Schema, Mapping[str, Any]], config: Union[Config, Mapping[str, Any]], entity: str,
             ctx: Optional[GenerationContext] = None) -> Iterator[dict[str, Any]]:
    """Rows of one entity, in position order. Row ``i`` depends only on the seed, so the output is repeatable."""
    context = ctx or get_context(schema, config)
    context.schema.entity(entity)  # unknown entity: KeyError now, not at the first row
    return context.rows(entity)


def extra_event(schema: Union[Schema, Mapping[str, Any]], config: Union[Config, Mapping[str, Any]], entity: str,
                batch: int, i: int) -> dict[str, Any]:
    """Another clean event for a batch of a stream (a volume spike needs more than the normal count)."""
    return get_context(schema, config).extra_event(entity, batch, i)


__all__ = ["extra_event", "ConfigError", "GenerationContext", "check_config", "clear_cache", "generate", "get_context",
           "resolve_volumes"]
