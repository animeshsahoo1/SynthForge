"""Data generation: values, distributions, keys and relationships.

Entry points for the runner and planner: ``resolve_volumes`` (exact row counts) and
``generate`` (rows of one entity, streamed in position order).
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

from synthforge.model import Config, Schema

from .check import ConfigError, check_config
from .relations import resolve_volumes
from .rows import GenerationContext


def generate(schema: Schema, config: Config, entity: str,
             ctx: Optional[GenerationContext] = None) -> Iterator[dict[str, Any]]:
    """Rows of one entity, in position order. Share ``ctx`` across entities of one run."""
    return (ctx or GenerationContext(schema, config)).rows(entity)


__all__ = ["ConfigError", "GenerationContext", "check_config", "generate", "resolve_volumes"]
