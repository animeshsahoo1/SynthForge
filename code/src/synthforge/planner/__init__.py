"""Planner stage for the runner (module 2 on top of module 1's data).

``make_plan(schema, config)`` and ``inject(schema, config, plan, entity, rows)`` are the stage functions the runner
calls. The engine itself lives in ``synthforge.defects``.
"""

from .stages import InjectionPlan, inject, make_plan

__all__ = ["InjectionPlan", "inject", "make_plan"]
