"""Planner stage for the runner (module 2 on top of module 1's data).

``make_plan(schema, config)`` and ``inject(schema, config, plan, entity, rows)`` are the stage functions the runner
calls (dataset mode); ``make_api_plan`` and ``make_pipeline_plan`` do the same for API and pipeline configs. The engine itself lives in ``synthforge.defects``.
"""

from .stages import InjectionPlan, default_stages, inject, make_api_plan, make_pipeline_plan, make_plan

__all__ = ["InjectionPlan", "default_stages", "inject", "make_api_plan", "make_pipeline_plan", "make_plan"]
